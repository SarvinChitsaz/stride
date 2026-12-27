from __future__ import annotations

import sqlite3

import pytest

import app.database as database_module
from app.database import MIGRATIONS, SCHEMA_VERSION, Database
from app.models import TaskStatus
from app.repository import TaskRepository
from app.validation import NewTaskData, TaskChanges


def make(title: str, description: str | None = None) -> NewTaskData:
    return NewTaskData(title=title, description=description)


def test_pbi01_ac1_add_assigns_id_status_and_timestamp(repository: TaskRepository):
    task = repository.add(make("کار اول", "توضیح"))
    assert task.id == 1
    assert task.status is TaskStatus.TODO
    assert task.created_at == "2026-10-28T10:00:01+00:00"
    assert repository.get(task.id) == task


def test_ids_are_unique_and_increasing(repository: TaskRepository):
    ids = [repository.add(make(f"کار {i}")).id for i in range(5)]
    assert ids == sorted(set(ids))


def test_get_missing_returns_none(repository: TaskRepository):
    assert repository.get(999) is None


def test_pbi04_ac2_list_is_newest_first(repository: TaskRepository):
    for title in ["اول", "دوم", "سوم"]:
        repository.add(make(title))
    assert [t.title for t in repository.list_all()] == ["سوم", "دوم", "اول"]


def test_same_second_ties_broken_by_id(database: Database):
    repo = TaskRepository(database, clock=lambda: "2026-10-28T10:00:00+00:00")
    repo.add(make("الف"))
    repo.add(make("ب"))
    assert [t.title for t in repo.list_all()] == ["ب", "الف"]


def test_list_empty(repository: TaskRepository):
    assert repository.list_all() == []
    assert repository.count() == 0


def test_null_description_round_trips(repository: TaskRepository):
    task = repository.add(make("بدون توضیح"))
    assert repository.get(task.id).description is None


def test_sql_injection_text_is_stored_as_plain_data(repository: TaskRepository):
    evil = "x'); DROP TABLE tasks; --"
    task = repository.add(make(evil))
    assert repository.get(task.id).title == evil
    assert repository.count() == 1


def test_pbi03_ac2_data_survives_new_connection(db_path):
    first = Database(db_path)
    first.initialize()
    TaskRepository(first).add(make("ماندگار", "پس از اجرای مجدد"))

    second = Database(db_path)
    second.initialize()
    tasks = TaskRepository(second).list_all()
    assert [(t.title, t.description) for t in tasks] == [("ماندگار", "پس از اجرای مجدد")]


def test_pbi03_ac3_initialize_creates_file_and_parent_dirs(tmp_path):
    path = tmp_path / "nested" / "dir" / "todo.db"
    Database(path).initialize()
    assert path.exists()
    assert Database(path).schema_version() == SCHEMA_VERSION


def test_pbi03_ac4_initialize_is_idempotent(database: Database):
    TaskRepository(database).add(make("قبل"))
    database.initialize()
    database.initialize()
    assert TaskRepository(database).count() == 1
    assert database.schema_version() == SCHEMA_VERSION


@pytest.mark.parametrize(
    "sql, params",
    [
        ("INSERT INTO tasks (title, status, created_at) VALUES (?, 'todo', 'x')", ("   ",)),
        ("INSERT INTO tasks (title, status, created_at) VALUES (?, 'todo', 'x')", ("ب" * 101,)),
        ("INSERT INTO tasks (title, status, created_at) VALUES (?, 'archived', 'x')", ("کار",)),
        ("INSERT INTO tasks (title, created_at) VALUES (NULL, 'x')", ()),
    ],
    ids=["blank-title", "long-title", "bad-status", "null-title"],
)
def test_database_constraints_are_a_second_line_of_defence(database: Database, sql, params):
    with pytest.raises(sqlite3.IntegrityError), database.connect() as conn:
        conn.execute(sql, params)


@pytest.mark.parametrize("assignment", ["status = 'archived'", "title = '   '", "title = NULL"])
def test_database_constraints_also_guard_updates(repository: TaskRepository, database: Database, assignment):
    task = repository.add(make("کار"))
    with pytest.raises(sqlite3.IntegrityError), database.connect() as conn:
        conn.execute(f"UPDATE tasks SET {assignment} WHERE id = ?", (task.id,))
    assert repository.get(task.id) == task


def test_status_defaults_to_todo_in_schema(database: Database):
    with database.connect() as conn:
        conn.execute("INSERT INTO tasks (title, created_at) VALUES ('کار', 'x')")
        assert conn.execute("SELECT status FROM tasks").fetchone()[0] == "todo"


def changes(**values) -> TaskChanges:
    return TaskChanges(values=values)


def test_pbi07_ac1_update_status(repository: TaskRepository):
    task = repository.add(make("کار"))
    updated = repository.update(task.id, changes(status="done"))
    assert updated.status is TaskStatus.DONE
    assert updated.updated_at == "2026-10-28T10:00:02+00:00"
    assert updated.created_at == task.created_at
    assert repository.get(task.id) == updated


def test_pbi08_ac1_update_title_and_description(repository: TaskRepository):
    task = repository.add(make("قدیم", "توضیح"))
    updated = repository.update(task.id, changes(title="جدید", description=None))
    assert (updated.title, updated.description, updated.status) == ("جدید", None, TaskStatus.TODO)


def test_pbi19_ac1_update_missing_returns_none(repository: TaskRepository):
    assert repository.update(999, changes(title="x")) is None
    assert repository.count() == 0


def test_pbi09_ac1_delete(repository: TaskRepository):
    keep = repository.add(make("بماند"))
    gone = repository.add(make("برود"))
    assert repository.delete(gone.id) is True
    assert repository.get(gone.id) is None
    assert [t.id for t in repository.list_all()] == [keep.id]


def test_pbi19_ac2_delete_missing_returns_false(repository: TaskRepository):
    assert repository.delete(999) is False


def test_update_sql_injection_text_is_plain_data(repository: TaskRepository):
    task = repository.add(make("کار"))
    evil = "x', status = 'done' WHERE 1=1; --"
    assert repository.update(task.id, changes(title=evil)).title == evil
    assert repository.get(task.id).status is TaskStatus.TODO


def test_pbi20_ac2_v1_database_is_upgraded_without_data_loss(db_path):
    with sqlite3.connect(db_path) as conn:
        conn.executescript(MIGRATIONS[0])
        conn.execute(
            "INSERT INTO tasks (title, description, status, created_at) VALUES (?, ?, 'todo', ?)",
            ("از اسپرینت ۱", "قدیمی", "2026-10-28T10:00:00+00:00"),
        )
        conn.execute("PRAGMA user_version = 1")
    conn.close()

    db = Database(db_path)
    db.initialize()
    assert db.schema_version() == SCHEMA_VERSION == 3
    repo = TaskRepository(db)
    [task] = repo.list_all()
    assert (task.title, task.description, task.updated_at) == ("از اسپرینت ۱", "قدیمی", None)
    assert repo.update(task.id, TaskChanges(values={"status": "done"})).status is TaskStatus.DONE


def test_cr1_ac7_v1_0_0_database_is_upgraded_and_old_tasks_become_medium(db_path):
    old_rows = [
        (1, "Buy bread", None, "todo", "2026-11-20T08:00:00+00:00", None),
        (4, "گزارش", "فاز دوم", "done", "2026-12-01T09:30:00+00:00", "2026-12-02T10:00:00+00:00"),
    ]
    with sqlite3.connect(db_path) as conn:
        for script in MIGRATIONS[:2]:
            conn.executescript(script)
        conn.executemany(
            "INSERT INTO tasks (id, title, description, status, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            old_rows,
        )
        conn.execute("PRAGMA user_version = 2")
    conn.close()

    db = Database(db_path)
    db.initialize()
    db.initialize()

    assert db.schema_version() == 3
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, title, description, status, created_at, updated_at, priority FROM tasks ORDER BY id"
        ).fetchall()
    assert [tuple(r) for r in rows] == [(*old, "medium") for old in old_rows]


@pytest.mark.parametrize("value", ["urgent", "High", "", None])
def test_cr1_ac1_database_rejects_unknown_priority(database: Database, value):
    with pytest.raises(sqlite3.IntegrityError), database.connect() as conn:
        conn.execute(
            "INSERT INTO tasks (title, created_at, priority) VALUES ('x', '2026-12-27T10:00:00+00:00', ?)",
            (value,),
        )


def test_cr1_failed_migration_leaves_schema_unchanged_and_can_be_repeated(db_path, monkeypatch):
    broken = [*MIGRATIONS[:2], MIGRATIONS[2] + "ALTER TABLE missing ADD COLUMN x TEXT;"]
    monkeypatch.setattr(database_module, "MIGRATIONS", broken)
    db = Database(db_path)
    with pytest.raises(sqlite3.OperationalError):
        db.initialize()
    assert db.schema_version() == 2

    monkeypatch.setattr(database_module, "MIGRATIONS", MIGRATIONS)
    db.initialize()
    assert db.schema_version() == 3
