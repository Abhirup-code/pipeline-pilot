# Pipeline Pilot

Test automation (Playwright, pytest, Locust) and a CI/CD pipeline (Docker, GitHub Actions, GHCR) for a small Flask task tracker.

A small, runnable test automation project. It tests a Flask task tracker (web page plus REST API) at three levels:

| Layer | Tool | What it covers |
|---|---|---|
| API tests | pytest + requests | CRUD, validation, paging, 400/404 handling |
| UI end-to-end tests | Playwright (Python) | add, complete, delete, empty-title error, HTML escaping |
| Load test | Locust | 20 users, mixed read/write traffic |
| CI | GitHub Actions | runs API and UI tests, builds and smoke-tests the Docker image, pushes it to GHCR |
| Container | Docker, gunicorn | non-root image with a health check |


## The API

`GET /api/tasks` returns a page, not the whole store:

```json
{ "total": 142, "offset": 0, "limit": 50, "tasks": [ … ] }
```

`limit` is 1 to 200 and defaults to 50, `offset` defaults to 0, and anything outside that
is a 400 rather than a silently clamped value. The rest is ordinary CRUD: `POST /api/tasks`,
`GET|PUT|DELETE /api/tasks/<id>`. A title is a string of 1 to 100 characters on both create
and update, and `done` has to be a real boolean.

## Run it

```bash
pip install -r requirements-dev.txt   # runtime deps come in via requirements.txt
playwright install chromium
pytest                      # 29 tests: 23 API, 6 UI
```

Load test (start the app in one terminal, run Locust in another):

```bash
python -m app.server
locust -f load/locustfile.py --headless -u 20 -r 10 -t 15s --host http://127.0.0.1:5000
```

Each virtual user creates a task, reads it, and deletes it, so the store stays the same size
for the whole run and the numbers describe a steady state rather than a store filling up.

## Sample load result

The figures that used to sit here were measured before the list endpoint was paged and before
the load test cleaned up after itself, so they described a response that grew for fifteen
seconds. Re-run the command above for a baseline that means something, and note that it is a
local measurement on a tiny in-memory app rather than a production benchmark.


## Run in Docker

```bash
docker compose up --build
# http://localhost:8000
```

## License

[Apache 2.0](LICENSE). Copyright 2026 Abhirup Khan.
