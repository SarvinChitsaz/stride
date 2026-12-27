from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import MAX_TASK_ID, TaskRepository
from app.validation import TaskChanges, TaskValidationError, validate_new_task, validate_task_update


@pytest.mark.parametrize("task_id", [MAX_TASK_ID + 1, -MAX_TASK_ID - 2, 10**30])
def test_bug01_repository_treats_unstorable_ids_as_missing(repository: TaskRepository, task_id: int):
    assert repository.get(task_id) is None
    assert repository.update(task_id, TaskChanges(values={"status": "done"})) is None
    assert repository.delete(task_id) is False


def test_bug01_largest_storable_id_still_works(repository: TaskRepository, database):
    with database.connect() as conn:
        conn.execute(
            "INSERT INTO tasks (id, title, status, created_at) VALUES (?, 'edge', 'todo', ?)",
            (MAX_TASK_ID, "2026-11-28T10:00:00+00:00"),
        )
    assert repository.get(MAX_TASK_ID).title == "edge"
    assert repository.delete(MAX_TASK_ID) is True


@pytest.mark.parametrize("title", ["a\ud800b", "\udfffx", "two lines", "two paragraphs"])
def test_bug02_bug03_title_rejects_surrogates_and_line_separators(title: str):
    with pytest.raises(TaskValidationError) as info:
        validate_new_task(title)
    assert [e.code for e in info.value.errors] == ["title_invalid_chars"]
    with pytest.raises(TaskValidationError):
        validate_task_update({"title": title})


def test_bug02_description_rejects_surrogates_but_keeps_line_breaks():
    with pytest.raises(TaskValidationError) as info:
        validate_new_task("ok", "bad \ud83d text")
    assert [e.code for e in info.value.errors] == ["description_invalid_chars"]
    assert validate_new_task("ok", "a b\nc\td").description == "a b\nc\td"
    assert validate_new_task("ok 😀", "full emoji 😀").title == "ok 😀"


def test_cr04_unexpected_error_returns_json_500_without_details(db_path, monkeypatch):
    app = create_app(db_path)

    def broken(*_args, **_kwargs):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(app.state.repository, "list_all", broken)
    with TestClient(app, raise_server_exceptions=False) as client:
        res = client.get("/api/tasks")
    assert res.status_code == 500
    assert res.headers["content-type"].startswith("application/json")
    assert res.json() == {"detail": "Something went wrong on the server. Please try again.", "errors": []}
    assert "disk I/O" not in res.text


@pytest.mark.parametrize("values", [{}, {"created_at": "2020-01-01"}, {"id": "5"}])
def test_cr03_update_refuses_columns_outside_the_whitelist(repository: TaskRepository, values):
    task = repository.add(validate_new_task("Guarded"))
    with pytest.raises(ValueError):
        repository.update(task.id, TaskChanges(values=values))
    assert repository.get(task.id) == task
