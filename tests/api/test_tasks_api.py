"""REST API tests: CRUD, validation, and error handling."""
import requests

def create(base, title="Write tests"):
    return requests.post(f"{base}/api/tasks", json={"title": title})

def test_health(base_url):
    r = requests.get(f"{base_url}/api/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}

def test_create_task_returns_201_and_body(base_url):
    r = create(base_url, "Buy milk")
    assert r.status_code == 201
    body = r.json()
    assert body["title"] == "Buy milk" and body["done"] is False and "id" in body

def test_create_rejects_empty_title(base_url):
    for title in ["", "   "]:
        r = create(base_url, title)
        assert r.status_code == 400 and r.json()["error"] == "title is required"

def test_create_rejects_missing_body(base_url):
    r = requests.post(f"{base_url}/api/tasks", data="not json")
    assert r.status_code == 400

def test_create_rejects_long_title(base_url):
    assert create(base_url, "x" * 101).status_code == 400

def test_get_task_and_404(base_url):
    tid = create(base_url).json()["id"]
    assert requests.get(f"{base_url}/api/tasks/{tid}").status_code == 200
    assert requests.get(f"{base_url}/api/tasks/999999").status_code == 404

def test_update_marks_done(base_url):
    tid = create(base_url).json()["id"]
    r = requests.put(f"{base_url}/api/tasks/{tid}", json={"done": True})
    assert r.status_code == 200 and r.json()["done"] is True

def test_update_rejects_blank_title(base_url):
    tid = create(base_url).json()["id"]
    r = requests.put(f"{base_url}/api/tasks/{tid}", json={"title": " "})
    assert r.status_code == 400

def test_delete_then_get_is_404(base_url):
    tid = create(base_url).json()["id"]
    assert requests.delete(f"{base_url}/api/tasks/{tid}").status_code == 204
    assert requests.get(f"{base_url}/api/tasks/{tid}").status_code == 404
    assert requests.delete(f"{base_url}/api/tasks/{tid}").status_code == 404

def test_list_contains_created_task(base_url):
    # The list used to be a bare array. It is an envelope now, so that it can say how many
    # tasks exist without having to send all of them.
    tid = create(base_url, "Listed task").json()["id"]
    body = requests.get(f"{base_url}/api/tasks?limit=200").json()
    assert tid in [t["id"] for t in body["tasks"]]
    assert body["total"] >= len(body["tasks"])

def test_update_rejects_a_title_that_is_not_a_string(base_url):
    # The validation ran on str(value) and the assignment ran on the value, so a JSON
    # number passed the check and then raised inside strip(): a 500 for a bad request.
    tid = create(base_url).json()["id"]
    for value in [123, 1.5, True, ["a"], {"a": 1}]:
        r = requests.put(f"{base_url}/api/tasks/{tid}", json={"title": value})
        assert r.status_code == 400, f"{value!r} should be rejected, got {r.status_code}"
        assert r.json()["error"] == "title must be a string"

def test_update_leaves_the_task_alone_when_it_rejects(base_url):
    tid = create(base_url, "Original").json()["id"]
    requests.put(f"{base_url}/api/tasks/{tid}", json={"title": 123})
    assert requests.get(f"{base_url}/api/tasks/{tid}").json()["title"] == "Original"

def test_update_still_accepts_a_real_title(base_url):
    tid = create(base_url).json()["id"]
    r = requests.put(f"{base_url}/api/tasks/{tid}", json={"title": "  Renamed  "})
    assert r.status_code == 200 and r.json()["title"] == "Renamed"

def test_update_enforces_the_same_length_limit_as_create(base_url):
    # Create refused 101 characters and update took 5000, so the limit was a formality:
    # post a short title, rename it to anything.
    tid = create(base_url).json()["id"]
    r = requests.put(f"{base_url}/api/tasks/{tid}", json={"title": "x" * 101})
    assert r.status_code == 400 and r.json()["error"] == "title too long"
    assert requests.get(f"{base_url}/api/tasks/{tid}").json()["title"] == "Write tests"

def test_update_accepts_a_title_right_at_the_limit(base_url):
    tid = create(base_url).json()["id"]
    r = requests.put(f"{base_url}/api/tasks/{tid}", json={"title": "x" * 100})
    assert r.status_code == 200 and len(r.json()["title"]) == 100

def test_update_requires_a_real_boolean_for_done(base_url):
    # bool("no") is True, so a client sending the string "no" got a task marked done.
    tid = create(base_url).json()["id"]
    for value in ["no", "false", "0", 0, 1, None, []]:
        r = requests.put(f"{base_url}/api/tasks/{tid}", json={"done": value})
        assert r.status_code == 400, f"{value!r} should be rejected, got {r.status_code}"
        assert r.json()["error"] == "done must be true or false"
    assert requests.get(f"{base_url}/api/tasks/{tid}").json()["done"] is False

def test_update_still_accepts_true_and_false(base_url):
    tid = create(base_url).json()["id"]
    assert requests.put(f"{base_url}/api/tasks/{tid}", json={"done": True}).json()["done"] is True
    assert requests.put(f"{base_url}/api/tasks/{tid}", json={"done": False}).json()["done"] is False

def test_each_test_starts_with_an_empty_store(base_url):
    # If this ever fails, some earlier test leaked state into this one.
    assert requests.get(f"{base_url}/api/tasks").json()["tasks"] == []

def test_ids_start_from_one_in_every_test(base_url):
    assert create(base_url).json()["id"] == 1

def test_list_is_bounded_by_default(base_url):
    # It used to return the whole store, however large. Locust creates tasks for as long
    # as it runs, so the load test was measuring a response that grew underneath it.
    for i in range(60):
        create(base_url, f"bulk {i}")
    body = requests.get(f"{base_url}/api/tasks").json()
    assert len(body["tasks"]) == 50
    assert body["total"] == 60
    assert body["limit"] == 50 and body["offset"] == 0

def test_list_pages_without_repeating_or_skipping(base_url):
    for i in range(20):
        create(base_url, f"page {i}")
    first = requests.get(f"{base_url}/api/tasks?limit=10&offset=0").json()["tasks"]
    second = requests.get(f"{base_url}/api/tasks?limit=10&offset=10").json()["tasks"]
    ids = [t["id"] for t in first + second]
    assert len(ids) == len(set(ids)) == 20

def test_list_rejects_a_page_size_it_cannot_serve(base_url):
    for query, message in [
        ("limit=0", "limit must be between 1 and 200"),
        ("limit=201", "limit must be between 1 and 200"),
        ("limit=abc", "limit must be a whole number"),
        ("offset=-1", "offset must be between 0 and 2147483648"),
    ]:
        r = requests.get(f"{base_url}/api/tasks?{query}")
        assert r.status_code == 400 and r.json()["error"] == message

def test_an_offset_past_the_end_is_an_empty_page_not_an_error(base_url):
    create(base_url)
    body = requests.get(f"{base_url}/api/tasks?offset=100000").json()
    assert body["tasks"] == [] and body["total"] == 1

def test_create_rejects_a_title_that_is_not_a_string(base_url):
    # Update was fixed for this and create was left with it, so {"title": 123} answered 500.
    for value in [123, 1.5, True, ["a"], {"a": 1}]:
        r = requests.post(f"{base_url}/api/tasks", json={"title": value})
        assert r.status_code == 400, f"{value!r} should be rejected, got {r.status_code}"
        assert r.json()["error"] == "title must be a string"

def test_create_still_rejects_a_missing_or_null_title(base_url):
    for body in [{}, {"title": None}]:
        r = requests.post(f"{base_url}/api/tasks", json=body)
        assert r.status_code == 400 and r.json()["error"] == "title is required"

def test_create_and_update_answer_the_same_way_for_the_same_bad_title(base_url):
    tid = create(base_url).json()["id"]
    posted = requests.post(f"{base_url}/api/tasks", json={"title": 123})
    put = requests.put(f"{base_url}/api/tasks/{tid}", json={"title": 123})
    assert posted.status_code == put.status_code == 400
    assert posted.json() == put.json()

def test_a_bad_create_leaves_nothing_behind(base_url):
    requests.post(f"{base_url}/api/tasks", json={"title": 123})
    assert requests.get(f"{base_url}/api/tasks").json()["total"] == 0
