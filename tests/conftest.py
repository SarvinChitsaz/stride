from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import Database
from app.main import create_app
from app.repository import TaskRepository


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "test-todo.db"


@pytest.fixture
def database(db_path: Path) -> Database:
    db = Database(db_path)
    db.initialize()
    return db


class FakeClock:
    def __init__(self) -> None:
        self.second = 0

    def __call__(self) -> str:
        self.second += 1
        return f"2026-10-28T10:00:{self.second:02d}+00:00"


@pytest.fixture
def repository(database: Database) -> TaskRepository:
    return TaskRepository(database, clock=FakeClock())


@pytest.fixture
def client(db_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(db_path)) as test_client:
        yield test_client
