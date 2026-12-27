from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import datetime, timezone

from app.database import Database
from app.models import Task, TaskPriority, TaskStatus
from app.validation import UPDATABLE_FIELDS, NewTaskData, TaskChanges

_COLUMNS = "id, title, description, status, priority, created_at, updated_at"

MAX_TASK_ID = 2**63 - 1


def _storable_id(task_id: int) -> bool:
    return -MAX_TASK_ID - 1 <= task_id <= MAX_TASK_ID


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class TaskRepository:
    def __init__(self, db: Database, clock: Callable[[], str] = utc_now_iso) -> None:
        self._db = db
        self._clock = clock

    @staticmethod
    def _row_to_task(row: sqlite3.Row) -> Task:
        return Task(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            status=TaskStatus(row["status"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            priority=TaskPriority(row["priority"]),
        )

    def add(self, data: NewTaskData) -> Task:
        created_at = self._clock()
        with self._db.connect() as conn:
            cursor = conn.execute(
                "INSERT INTO tasks (title, description, status, priority, created_at) VALUES (?, ?, ?, ?, ?)",
                (data.title, data.description, TaskStatus.TODO.value, data.priority, created_at),
            )
            task_id = cursor.lastrowid
        assert task_id is not None
        return Task(
            id=task_id,
            title=data.title,
            description=data.description,
            status=TaskStatus.TODO,
            created_at=created_at,
            priority=TaskPriority(data.priority),
        )

    def get(self, task_id: int) -> Task | None:
        if not _storable_id(task_id):
            return None
        with self._db.connect() as conn:
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM tasks WHERE id = ?",
                (task_id,),
            ).fetchone()
        return self._row_to_task(row) if row else None

    def list_all(self) -> list[Task]:
        with self._db.connect() as conn:
            rows = conn.execute(f"SELECT {_COLUMNS} FROM tasks ORDER BY created_at DESC, id DESC").fetchall()
        return [self._row_to_task(r) for r in rows]

    def update(self, task_id: int, changes: TaskChanges) -> Task | None:
        if not changes.values or not set(changes.values) <= set(UPDATABLE_FIELDS):
            raise ValueError(f"Only {', '.join(UPDATABLE_FIELDS)} can be updated.")
        if not _storable_id(task_id):
            return None
        columns = {**changes.values, "updated_at": self._clock()}
        assignments = ", ".join(f"{name} = ?" for name in columns)
        with self._db.connect() as conn:
            cursor = conn.execute(
                f"UPDATE tasks SET {assignments} WHERE id = ?", (*columns.values(), task_id)
            )
            if cursor.rowcount == 0:
                return None
            row = conn.execute(f"SELECT {_COLUMNS} FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return self._row_to_task(row)

    def delete(self, task_id: int) -> bool:
        if not _storable_id(task_id):
            return False
        with self._db.connect() as conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cursor.rowcount > 0

    def count(self) -> int:
        with self._db.connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
