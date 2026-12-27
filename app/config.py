from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "todo.db"
STATIC_DIR = PROJECT_ROOT / "static"

TITLE_MAX_LENGTH = 100
DESCRIPTION_MAX_LENGTH = 1000


@dataclass(frozen=True)
class Settings:
    db_path: Path
    host: str
    port: int

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            db_path=Path(os.environ.get("TODO_DB_PATH", DEFAULT_DB_PATH)),
            host=os.environ.get("TODO_HOST", "127.0.0.1"),
            port=int(os.environ.get("TODO_PORT", "8000")),
        )
