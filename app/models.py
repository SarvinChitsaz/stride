from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class TaskStatus(str, Enum):
    TODO = "todo"
    DONE = "done"


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


DEFAULT_PRIORITY = TaskPriority.MEDIUM


@dataclass(frozen=True)
class Task:
    id: int
    title: str
    description: str | None
    status: TaskStatus
    created_at: str
    updated_at: str | None = None
    priority: TaskPriority = DEFAULT_PRIORITY

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status.value,
            "priority": self.priority.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
