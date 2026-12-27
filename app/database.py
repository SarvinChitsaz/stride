from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS tasks (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        title       TEXT    NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
        description TEXT             CHECK (description IS NULL OR length(description) <= 1000),
        status      TEXT    NOT NULL DEFAULT 'todo' CHECK (status IN ('todo', 'done')),
        created_at  TEXT    NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_tasks_created_at ON tasks (created_at);
    """,
    """
    ALTER TABLE tasks ADD COLUMN updated_at TEXT;
    """,
    """
    ALTER TABLE tasks ADD COLUMN priority TEXT NOT NULL DEFAULT 'medium'
        CHECK (priority IN ('low', 'medium', 'high'));
    """,
]

SCHEMA_VERSION = len(MIGRATIONS)


class Database:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            current = conn.execute("PRAGMA user_version").fetchone()[0]
            for version in range(current, SCHEMA_VERSION):
                conn.executescript(
                    f"BEGIN IMMEDIATE; {MIGRATIONS[version]} PRAGMA user_version = {version + 1}; COMMIT;"
                )

    def schema_version(self) -> int:
        with self.connect() as conn:
            return conn.execute("PRAGMA user_version").fetchone()[0]

    def is_healthy(self) -> bool:
        try:
            with self.connect() as conn:
                conn.execute("SELECT 1 FROM tasks LIMIT 1")
            return True
        except sqlite3.Error:
            return False
