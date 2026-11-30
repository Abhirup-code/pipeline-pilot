import threading, time
import pytest, requests
from werkzeug.serving import make_server
from app.server import create_app

PORT = 5055
BASE = f"http://127.0.0.1:{PORT}"


@pytest.fixture(scope="session")
def app():
    """One app for the whole run, so there is one server and one port."""
    return create_app()


@pytest.fixture(scope="session")
def base_url(app):
    srv = make_server("127.0.0.1", PORT, app)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    for _ in range(50):
        try:
            requests.get(BASE + "/api/health", timeout=0.5); break
        except requests.ConnectionError:
            time.sleep(0.1)
    yield BASE
    srv.shutdown()


@pytest.fixture(autouse=True)
def clean_store(app):
    """Every test starts with an empty store.

    The API and UI suites share one server, so without this they shared one pile of tasks:
    every test ran against whatever the tests before it had left behind, and the ids kept
    climbing. Nothing failed while the suite stayed small, which is the point at which this
    kind of coupling is cheapest to remove.
    """
    app.store["tasks"].clear()
    app.store["next"] = 1
    yield
