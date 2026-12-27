from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.config import DESCRIPTION_MAX_LENGTH, TITLE_MAX_LENGTH
from app.models import DEFAULT_PRIORITY, TaskPriority, TaskStatus


class TaskCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "title": "Read chapter 3",
                    "description": "Before the next coordination meeting",
                    "priority": "high",
                }
            ]
        },
    )

    title: str | None = Field(
        default=None,
        description=f"Required. 1–{TITLE_MAX_LENGTH} visible characters after trimming.",
    )
    description: str | None = Field(
        default=None,
        description=f"Optional. Up to {DESCRIPTION_MAX_LENGTH} characters; empty becomes null.",
    )
    priority: str | None = Field(
        default=None,
        description=f'Optional. "low", "medium" or "high"; "{DEFAULT_PRIORITY.value}" if missing or null.',
    )


class TaskUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {"status": "done"},
                {"priority": "high"},
                {"title": "Read chapter 4", "description": None},
            ]
        },
    )

    title: str | None = Field(
        default=None,
        description=f"New title; same rules as on create (1–{TITLE_MAX_LENGTH} visible characters).",
    )
    description: str | None = Field(default=None, description="New description; null or empty clears it.")
    status: str | None = Field(default=None, description='"todo" or "done".')
    priority: str | None = Field(default=None, description='"low", "medium" or "high".')


class TaskOut(BaseModel):
    id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    created_at: str = Field(description="ISO 8601 timestamp in UTC")
    updated_at: str | None = Field(
        description="ISO 8601 timestamp in UTC of the last edit or status change; null if never changed"
    )


class FieldErrorOut(BaseModel):
    field: str
    code: str
    message: str


class ErrorOut(BaseModel):
    detail: str
    errors: list[FieldErrorOut] = []


class HealthOut(BaseModel):
    status: str
    version: str
    schema_version: int
