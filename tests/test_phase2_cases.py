from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import MIGRATIONS, SCHEMA_VERSION
from app.main import create_app

pytestmark = pytest.mark.phase2

SQLITE_MAX_ID = 2**63 - 1


def codes(response) -> dict[str, str]:
    return {e["field"]: e["code"] for e in response.json()["errors"]}


def create(client: TestClient, title: str = "Task", description: str | None = None) -> dict:
    res = client.post("/api/tasks", json={"title": title, "description": description})
    assert res.status_code == 201, res.text
    return res.json()


def all_tasks(client: TestClient) -> list[dict]:
    res = client.get("/api/tasks")
    assert res.status_code == 200
    return res.json()


def test_tc01_create_valid_task(client: TestClient):
    res = client.post("/api/tasks", json={"title": "Prepare test plan", "description": "Phase 2, section 3"})
    assert res.status_code == 201
    body = res.json()
    assert body["title"] == "Prepare test plan"
    assert body["description"] == "Phase 2, section 3"
    assert body["status"] == "todo"
    assert body["updated_at"] is None
    assert res.headers["Location"] == f"/api/tasks/{body['id']}"
    assert all_tasks(client) == [body]


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        ({}, "title_required"),
        ({"title": None}, "title_required"),
        ({"title": ""}, "title_required"),
        ({"title": "     "}, "title_required"),
        ({"title": "‌​"}, "title_required"),
        ({"title": 123}, "invalid_type"),
    ],
    ids=["missing", "null", "empty", "spaces", "invisible-only", "number"],
)
def test_tc02_create_with_invalid_title_is_rejected(client: TestClient, payload, code):
    res = client.post("/api/tasks", json=payload)
    assert res.status_code == 422
    assert codes(res)["title"] == code
    assert all_tasks(client) == []


@pytest.mark.parametrize(
    ("length", "accepted"),
    [(0, False), (1, True), (2, True), (99, True), (100, True), (101, False)],
)
def test_tc03_title_length_boundaries(client: TestClient, length: int, accepted: bool):
    res = client.post("/api/tasks", json={"title": "t" * length})
    if accepted:
        assert res.status_code == 201
        assert len(res.json()["title"]) == length
    else:
        assert res.status_code == 422
        assert codes(res)["title"] in {"title_required", "title_too_long"}


@pytest.mark.parametrize(
    ("length", "accepted"),
    [(0, True), (1, True), (999, True), (1000, True), (1001, False)],
)
def test_tc04_description_length_boundaries(client: TestClient, length: int, accepted: bool):
    res = client.post("/api/tasks", json={"title": "Task", "description": "d" * length})
    if accepted:
        assert res.status_code == 201
        assert res.json()["description"] == ("d" * length or None)
    else:
        assert res.status_code == 422
        assert codes(res)["description"] == "description_too_long"


def test_tc05_view_list_empty_and_newest_first(client: TestClient):
    assert all_tasks(client) == []
    first = create(client, "First")
    second = create(client, "Second", "with a description")
    third = create(client, "Third")
    listed = all_tasks(client)
    assert [t["id"] for t in listed] == [third["id"], second["id"], first["id"]]
    assert listed[1] == second
    assert set(listed[0]) == {"id", "title", "description", "status", "priority", "created_at", "updated_at"}


def test_tc06_view_single_task_existing_and_missing(client: TestClient):
    task = create(client, "Look me up")
    assert client.get(f"/api/tasks/{task['id']}").json() == task
    res = client.get(f"/api/tasks/{task['id'] + 1}")
    assert res.status_code == 404
    assert res.json()["detail"] == "No task with this ID was found."


def test_tc07_edit_title_and_description(client: TestClient):
    task = create(client, "Draft", "old text")
    changes = {"title": "  Final version  ", "description": "new text"}
    res = client.patch(f"/api/tasks/{task['id']}", json=changes)
    assert res.status_code == 200
    edited = res.json()
    assert (edited["title"], edited["description"]) == ("Final version", "new text")
    assert edited["created_at"] == task["created_at"]
    assert edited["updated_at"] is not None
    cleared = client.patch(f"/api/tasks/{task['id']}", json={"description": ""}).json()
    assert cleared["description"] is None
    assert cleared["title"] == "Final version"


@pytest.mark.parametrize(
    ("new_title", "accepted"),
    [("", False), ("e", True), ("e" * 100, True), ("e" * 101, False)],
    ids=["len0", "len1", "len100", "len101"],
)
def test_tc08_edit_title_length_boundaries(client: TestClient, new_title: str, accepted: bool):
    task = create(client, "Original")
    res = client.patch(f"/api/tasks/{task['id']}", json={"title": new_title})
    stored = client.get(f"/api/tasks/{task['id']}").json()
    if accepted:
        assert res.status_code == 200
        assert stored["title"] == new_title
    else:
        assert res.status_code == 422
        assert stored == task


def test_tc09_change_status_both_ways(client: TestClient):
    task = create(client, "Toggle me")
    done = client.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
    assert done.status_code == 200
    assert done.json()["status"] == "done"
    back = client.patch(f"/api/tasks/{task['id']}", json={"status": "todo"})
    assert back.json()["status"] == "todo"
    assert back.json()["title"] == "Toggle me"


@pytest.mark.parametrize(
    "bad_status", ["DONE", "in_progress", "", " done", None, 1, True], ids=repr
)
def test_tc10_invalid_status_is_rejected(client: TestClient, bad_status):
    task = create(client, "Keep status")
    res = client.patch(f"/api/tasks/{task['id']}", json={"status": bad_status})
    assert res.status_code == 422
    assert codes(res)["status"] in {"status_invalid", "invalid_type"}
    assert client.get(f"/api/tasks/{task['id']}").json()["status"] == "todo"


def test_tc11_delete_existing_task(client: TestClient):
    keep = create(client, "Keep")
    gone = create(client, "Delete me")
    res = client.delete(f"/api/tasks/{gone['id']}")
    assert res.status_code == 204
    assert res.content == b""
    assert client.get(f"/api/tasks/{gone['id']}").status_code == 404
    assert all_tasks(client) == [keep]


def test_tc12_delete_missing_or_already_deleted_task(client: TestClient):
    task = create(client, "Once")
    assert client.delete("/api/tasks/999").status_code == 404
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 204
    second = client.delete(f"/api/tasks/{task['id']}")
    assert second.status_code == 404
    assert second.json()["detail"] == "No task with this ID was found."


@pytest.mark.parametrize(
    "task_id",
    [-1, 0, SQLITE_MAX_ID, SQLITE_MAX_ID + 1, 10**20],
    ids=["-1", "0", "2^63-1", "2^63", "10^20"],
)
@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_tc13_task_id_boundaries_give_404_not_500(client: TestClient, method: str, task_id: int):
    create(client, "id 1 exists")
    kwargs = {"json": {"status": "done"}} if method == "PATCH" else {}
    res = client.request(method, f"/api/tasks/{task_id}", **kwargs)
    assert res.status_code == 404
    assert res.json()["detail"] == "No task with this ID was found."


@pytest.mark.parametrize(
    ("method", "path", "body", "field", "code"),
    [
        ("POST", "/api/tasks", b'{"title": "x"', "body", "invalid_json"),
        ("POST", "/api/tasks", b"[1, 2]", "body", "invalid_body"),
        ("POST", "/api/tasks", b'{"title": "x", "status": "done"}', "status", "unknown_field"),
        ("POST", "/api/tasks", b'{"title": "x", "id": 7}', "id", "unknown_field"),
        ("PATCH", "/api/tasks/1", b"{}", "body", "no_changes"),
        ("PATCH", "/api/tasks/1", b'{"created_at": "2020-01-01"}', "created_at", "unknown_field"),
        ("PATCH", "/api/tasks/abc", b'{"status": "done"}', "task_id", "invalid_type"),
    ],
    ids=["broken-json", "array-body", "status-on-create", "id-on-create", "empty-patch", "edit-created_at",
         "id-not-integer"],
)
def test_tc14_malformed_requests_are_rejected(client: TestClient, method, path, body, field, code):
    task = create(client, "Untouched")
    res = client.request(method, path, content=body, headers={"Content-Type": "application/json"})
    assert res.status_code == 422
    assert codes(res)[field] == code
    assert all_tasks(client) == [task]


@pytest.mark.parametrize(
    ("title", "stored"),
    [
        ("می‌خواهم گزارش را بنویسم", "می‌خواهم گزارش را بنویسم"),
        ("<script>alert(1)</script>", "<script>alert(1)</script>"),
        ("x'; DROP TABLE tasks; --", "x'; DROP TABLE tasks; --"),
        ("Emoji 😀 ok", "Emoji 😀 ok"),
        ("é", "é"),
    ],
    ids=["persian-zwnj", "html", "sql", "emoji", "nfc"],
)
def test_tc15_valid_character_classes_are_stored_exactly(client: TestClient, title: str, stored: str):
    task = create(client, title, "line 1\nline 2\ttab")
    assert task["title"] == stored
    assert task["description"] == "line 1\nline 2\ttab"
    assert client.get(f"/api/tasks/{task['id']}").json()["title"] == stored
    assert len(all_tasks(client)) == 1


@pytest.mark.parametrize(
    ("raw_json", "field", "code"),
    [
        (b'{"title": "two\\nlines"}', "title", "title_invalid_chars"),
        (b'{"title": "tab\\there"}', "title", "title_invalid_chars"),
        (b'{"title": "two\\u2028lines"}', "title", "title_invalid_chars"),
        (b'{"title": "two\\u2029paragraphs"}', "title", "title_invalid_chars"),
        (b'{"title": "bad \\ud800 char"}', "title", "title_invalid_chars"),
        (b'{"title": "ok", "description": "nul \\u0000 inside"}', "description", "description_invalid_chars"),
        (b'{"title": "ok", "description": "bad \\udfff"}', "description", "description_invalid_chars"),
    ],
    ids=["newline", "tab", "line-separator", "paragraph-separator", "surrogate-title", "nul",
         "surrogate-description"],
)
def test_tc16_invalid_character_classes_are_rejected(client: TestClient, raw_json, field, code):
    res = client.post("/api/tasks", content=raw_json, headers={"Content-Type": "application/json"})
    assert res.status_code == 422
    assert codes(res)[field] == code
    assert all_tasks(client) == []


def test_tc17_all_changes_survive_a_restart(db_path: Path):
    with TestClient(create_app(db_path)) as first_run:
        kept = create(first_run, "Kept")
        edited = create(first_run, "Before edit")
        deleted = create(first_run, "Will be deleted")
        first_run.patch(f"/api/tasks/{edited['id']}", json={"title": "After edit", "status": "done"})
        first_run.delete(f"/api/tasks/{deleted['id']}")
        before = all_tasks(first_run)

    with TestClient(create_app(db_path)) as second_run:
        after = all_tasks(second_run)
    assert after == before
    assert [(t["title"], t["status"]) for t in after] == [("After edit", "done"), ("Kept", "todo")]
    assert kept in after


def test_tc18_sprint1_database_is_upgraded_and_usable(db_path: Path):
    with sqlite3.connect(db_path) as conn:
        conn.executescript(MIGRATIONS[0])
        conn.execute(
            "INSERT INTO tasks (title, description, status, created_at) VALUES (?, ?, 'todo', ?)",
            ("Old task", None, "2026-11-01T08:00:00+00:00"),
        )
        conn.execute("PRAGMA user_version = 1")
    conn.close()

    with TestClient(create_app(db_path)) as client:
        assert client.get("/api/health").json()["schema_version"] == SCHEMA_VERSION
        [old] = all_tasks(client)
        assert (old["title"], old["updated_at"]) == ("Old task", None)
        assert client.patch(f"/api/tasks/{old['id']}", json={"status": "done"}).json()["status"] == "done"
        assert client.delete(f"/api/tasks/{old['id']}").status_code == 204
