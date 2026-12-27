from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient


def stored_priority(db_path: Path, task_id: int) -> str:
    with closing(sqlite3.connect(db_path)) as conn:
        return conn.execute("SELECT priority FROM tasks WHERE id = ?", (task_id,)).fetchone()[0]


def test_cr1_tc21_new_task_with_untouched_priority_is_stored_as_medium(client: TestClient, db_path: Path):
    res = client.post("/api/tasks", json={"title": "Read chapter 5"})
    assert res.status_code == 201
    task = res.json()
    assert task["priority"] == "medium"
    assert stored_priority(db_path, task["id"]) == "medium"


def test_cr1_tc22_medium_task_changed_to_high_is_stored_and_listed_as_high(client: TestClient, db_path: Path):
    task = client.post("/api/tasks", json={"title": "Read chapter 5"}).json()
    assert stored_priority(db_path, task["id"]) == "medium"

    res = client.patch(f"/api/tasks/{task['id']}", json={"priority": "high"})
    assert res.status_code == 200
    assert stored_priority(db_path, task["id"]) == "high"
    [listed] = client.get("/api/tasks").json()
    assert (listed["id"], listed["title"], listed["priority"]) == (task["id"], "Read chapter 5", "high")
