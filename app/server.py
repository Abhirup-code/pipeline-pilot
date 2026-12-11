"""Small task tracker used as the system under test (SUT)."""
from flask import Flask, jsonify, request, render_template_string

PAGE = """<!doctype html><html><head><title>Task Tracker</title></head><body>
<h1>Task Tracker</h1>
<form id="form"><input id="title" placeholder="New task" aria-label="Task title">
<button id="add" type="submit">Add</button></form>
<p id="error" role="alert" style="color:red"></p>
<ul id="list"></ul>
<p id="more" style="color:#555"></p>
<script>
// The API pages at 50 by default and this asked for the default, so task 51 onwards simply
// were not in the response and the page said nothing about it. It asks for the most a page
// can hold and says plainly when there are more than that.
const PAGE_SIZE=200;
// Escaping < alone kept tags out, which is what matters, but it left & as it came: a task
// called "AT&amp;T" was drawn as "AT&T", and anyone who typed an entity saw the character it
// stands for rather than what they wrote. & goes first, or it would re-escape its own output.
function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}
async function load(){const r=await fetch('/api/tasks?limit='+PAGE_SIZE);const b=await r.json();const t=b.tasks;
 document.getElementById('more').textContent=
  b.total>t.length?`Showing ${t.length} of ${b.total} tasks.`:'';
 const l=document.getElementById('list');l.innerHTML='';
 t.forEach(x=>{const li=document.createElement('li');li.dataset.id=x.id;
  li.innerHTML=`<span class="title" style="text-decoration:${x.done?'line-through':'none'}">${esc(x.title)}</span>
  <button class="done">Done</button> <button class="del">Delete</button>`;
  li.querySelector('.done').onclick=()=>act(fetch('/api/tasks/'+x.id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({done:!x.done})}));
  li.querySelector('.del').onclick=()=>act(fetch('/api/tasks/'+x.id,{method:'DELETE'}));
  l.appendChild(li)})}
// Done and Delete reloaded the list and said nothing either way, so a failure looked like a
// click that did not register, and the message left over from an earlier failed add stayed on
// screen through every one of them. Every action now clears the message or sets its own.
async function act(pending){const e=document.getElementById('error');
 try{const r=await pending;
  e.textContent=r.ok?'':((await r.json().catch(()=>({}))).error||'That did not work. Try again.');
  await load();return r.ok}
 catch(err){e.textContent='Cannot reach the server.';return false}}
document.getElementById('form').onsubmit=async e=>{e.preventDefault();
 const title=document.getElementById('title').value;
 const ok=await act(fetch('/api/tasks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title})}));
 if(ok)document.getElementById('title').value=''};
load();
</script></body></html>"""

# One limit, used by both the create and the update path. It lived as a literal in create
# only, so a title that could not be posted could still be put: create "x", then rename it
# to five thousand characters and the store took it.
MAX_TITLE = 100
# The list endpoint returned every task in the store, in full, with no way to ask for less.
# That is fine with ten tasks and not with ten thousand, and the Locust run creates tasks
# for as long as it runs, so the load test was measuring a response that grew under it.
DEFAULT_LIMIT = 50
MAX_LIMIT = 200


def create_app():
    app = Flask(__name__)
    store = {"tasks": {}, "next": 1}

    @app.get("/")
    def index():
        return render_template_string(PAGE)

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @app.get("/api/tasks")
    def list_tasks():
        def number(name, default, low, high):
            raw = request.args.get(name)
            if raw is None:
                return default, None
            try:
                value = int(raw)
            except ValueError:
                return None, f"{name} must be a whole number"
            if not low <= value <= high:
                return None, f"{name} must be between {low} and {high}"
            return value, None

        limit, bad = number("limit", DEFAULT_LIMIT, 1, MAX_LIMIT)
        if bad:
            return jsonify(error=bad), 400
        offset, bad = number("offset", 0, 0, 2**31)
        if bad:
            return jsonify(error=bad), 400

        tasks = list(store["tasks"].values())
        return jsonify(
            total=len(tasks),
            offset=offset,
            limit=limit,
            tasks=tasks[offset:offset + limit],
        )

    @app.post("/api/tasks")
    def create_task():
        data = request.get_json(silent=True) or {}
        # The same check update already makes. Without it a JSON number reached strip() and
        # raised AttributeError, so {"title": 123} came back as a 500 with a stack trace for
        # what is an ordinary bad request, and the README already said a title is a string
        # on both paths.
        if "title" in data and data["title"] is not None and not isinstance(data["title"], str):
            return jsonify(error="title must be a string"), 400
        title = (data.get("title") or "").strip()
        if not title:
            return jsonify(error="title is required"), 400
        if len(title) > MAX_TITLE:
            return jsonify(error="title too long"), 400
        t = {"id": store["next"], "title": title, "done": False}
        store["tasks"][t["id"]] = t
        store["next"] += 1
        return jsonify(t), 201

    @app.get("/api/tasks/<int:tid>")
    def get_task(tid):
        t = store["tasks"].get(tid)
        return (jsonify(t), 200) if t else (jsonify(error="not found"), 404)

    @app.put("/api/tasks/<int:tid>")
    def update_task(tid):
        t = store["tasks"].get(tid)
        if not t:
            return jsonify(error="not found"), 404
        data = request.get_json(silent=True) or {}
        if "title" in data:
            # The check ran on str(value) and the assignment ran on the value itself, so a
            # JSON number passed validation and then raised AttributeError inside strip().
            # A client sending {"title": 123} got a 500 and a stack trace for what is a
            # perfectly ordinary bad request.
            if not isinstance(data["title"], str):
                return jsonify(error="title must be a string"), 400
            title = data["title"].strip()
            if not title:
                return jsonify(error="title is required"), 400
            if len(title) > MAX_TITLE:
                return jsonify(error="title too long"), 400
            t["title"] = title
        if "done" in data:
            # bool() accepts anything, so {"done": "no"} marked the task done and
            # {"done": "false"} did too. Any non-empty string is truthy in Python, which
            # makes the two most likely ways a client gets this wrong both fail silently
            # and in the direction nobody wants.
            if not isinstance(data["done"], bool):
                return jsonify(error="done must be true or false"), 400
            t["done"] = data["done"]
        return jsonify(t)

    @app.delete("/api/tasks/<int:tid>")
    def delete_task(tid):
        if store["tasks"].pop(tid, None) is None:
            return jsonify(error="not found"), 404
        return "", 204

    # Exposed so a test can reset the state between cases. The store is a closure over
    # create_app, which is right for the app and leaves a test suite sharing one server
    # with no way to get back to a known starting point.
    app.store = store
    return app

if __name__ == "__main__":
    create_app().run(port=5000)
