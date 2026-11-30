"""Load test: mixed read/write traffic against the task API.

Every task this file creates, it deletes. The earlier version only created, so the store grew
for the whole run: the list response got longer every second and the numbers in the README are
the average of a curve rather than a steady state. A load test that changes the shape of the
system under it is measuring its own side effects.
"""
from locust import HttpUser, task, between


class TaskUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task(5)
    def list_tasks(self):
        # Ask for a page, the way a real client would.
        self.client.get("/api/tasks?limit=20", name="/api/tasks?limit")

    @task(2)
    def create_read_delete(self):
        r = self.client.post("/api/tasks", json={"title": "load task"})
        if r.status_code != 201:
            return
        tid = r.json()["id"]
        self.client.get(f"/api/tasks/{tid}", name="/api/tasks/[id]")
        self.client.delete(f"/api/tasks/{tid}", name="/api/tasks/[id]")

    @task(1)
    def health(self):
        self.client.get("/api/health")
