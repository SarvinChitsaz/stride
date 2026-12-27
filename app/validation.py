from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field

from app.config import DESCRIPTION_MAX_LENGTH, TITLE_MAX_LENGTH
from app.models import DEFAULT_PRIORITY, TaskPriority, TaskStatus

UPDATABLE_FIELDS = ("title", "description", "status", "priority")

_INVISIBLE_CATEGORIES = {"Zs", "Zl", "Zp", "Cc", "Cf"}
_ALLOWED_DESCRIPTION_CONTROLS = {"\n", "\r", "\t"}
_TITLE_FORBIDDEN_CATEGORIES = {"Cc", "Cs", "Zl", "Zp"}
_DESCRIPTION_FORBIDDEN_CATEGORIES = {"Cc", "Cs"}


@dataclass(frozen=True)
class FieldError:
    field: str
    code: str
    message: str

    def to_dict(self) -> dict:
        return {"field": self.field, "code": self.code, "message": self.message}


@dataclass
class TaskValidationError(Exception):
    errors: list[FieldError] = field(default_factory=list)

    def __str__(self) -> str:
        return "; ".join(f"{e.field}: {e.code}" for e in self.errors)


@dataclass(frozen=True)
class NewTaskData:
    title: str
    description: str | None
    priority: str = DEFAULT_PRIORITY.value


@dataclass(frozen=True)
class TaskChanges:
    values: dict[str, str | None]


def _is_invisible(ch: str) -> bool:
    return ch.isspace() or unicodedata.category(ch) in _INVISIBLE_CATEGORIES


def _trim(text: str) -> str:
    start, end = 0, len(text)
    while start < end and _is_invisible(text[start]):
        start += 1
    while end > start and _is_invisible(text[end - 1]):
        end -= 1
    return text[start:end]


def _has_forbidden_chars(
    text: str, categories: set[str], allowed: set[str] | frozenset[str] = frozenset()
) -> bool:
    return any(unicodedata.category(ch) in categories and ch not in allowed for ch in text)


def _validate_title(raw: object) -> tuple[str | None, FieldError | None]:
    if raw is None:
        return None, FieldError("title", "title_required", "Title is required.")
    if not isinstance(raw, str):
        return None, FieldError("title", "invalid_type", "Title must be text.")

    title = _trim(unicodedata.normalize("NFC", raw))
    if not title:
        return None, FieldError("title", "title_required", "Title can't be empty or only spaces.")
    if _has_forbidden_chars(title, _TITLE_FORBIDDEN_CATEGORIES):
        return None, FieldError(
            "title", "title_invalid_chars", "Title must be a single line without control characters."
        )
    if len(title) > TITLE_MAX_LENGTH:
        return None, FieldError(
            "title",
            "title_too_long",
            f"Title can be at most {TITLE_MAX_LENGTH} characters.",
        )
    return title, None


def _validate_description(raw: object) -> tuple[str | None, FieldError | None]:
    if raw is None:
        return None, None
    if not isinstance(raw, str):
        return None, FieldError("description", "invalid_type", "Description must be text.")

    description = _trim(unicodedata.normalize("NFC", raw))
    if not description:
        return None, None
    if _has_forbidden_chars(description, _DESCRIPTION_FORBIDDEN_CATEGORIES, _ALLOWED_DESCRIPTION_CONTROLS):
        return None, FieldError(
            "description", "description_invalid_chars", "Description contains characters that aren't allowed."
        )
    if len(description) > DESCRIPTION_MAX_LENGTH:
        return None, FieldError(
            "description",
            "description_too_long",
            f"Description can be at most {DESCRIPTION_MAX_LENGTH:,} characters.",
        )
    return description, None


def _validate_priority(raw: object) -> tuple[str | None, FieldError | None]:
    if isinstance(raw, str) and raw in {p.value for p in TaskPriority}:
        return raw, None
    if raw is not None and not isinstance(raw, str):
        return None, FieldError("priority", "invalid_type", "Priority must be text.")
    return None, FieldError("priority", "priority_invalid", 'Priority must be "low", "medium" or "high".')


def validate_new_task(title: object, description: object = None, priority: object = None) -> NewTaskData:
    clean_title, title_error = _validate_title(title)
    clean_description, description_error = _validate_description(description)

    if priority is None:
        priority = DEFAULT_PRIORITY.value
    clean_priority, priority_error = _validate_priority(priority)

    errors = [e for e in (title_error, description_error, priority_error) if e is not None]
    if errors:
        raise TaskValidationError(errors)

    assert clean_title is not None and clean_priority is not None
    return NewTaskData(title=clean_title, description=clean_description, priority=clean_priority)


def _validate_status(raw: object) -> tuple[str | None, FieldError | None]:
    if isinstance(raw, str) and raw in {s.value for s in TaskStatus}:
        return raw, None
    if raw is not None and not isinstance(raw, str):
        return None, FieldError("status", "invalid_type", "Status must be text.")
    return None, FieldError("status", "status_invalid", 'Status must be "todo" or "done".')


def validate_task_update(raw: Mapping[str, object]) -> TaskChanges:
    unknown = [k for k in raw if k not in UPDATABLE_FIELDS]
    if unknown:
        raise TaskValidationError(
            [FieldError(k, "unknown_field", f"Field '{k}' can't be edited.") for k in unknown]
        )
    if not raw:
        raise TaskValidationError(
            [
                FieldError(
                    "body",
                    "no_changes",
                    "Send at least one of title, description, status or priority.",
                )
            ]
        )

    validators = {
        "title": _validate_title,
        "description": _validate_description,
        "status": _validate_status,
        "priority": _validate_priority,
    }
    values: dict[str, str | None] = {}
    errors: list[FieldError] = []
    for name in UPDATABLE_FIELDS:
        if name not in raw:
            continue
        value, error = validators[name](raw[name])
        if error is not None:
            errors.append(error)
        else:
            values[name] = value
    if errors:
        raise TaskValidationError(errors)
    return TaskChanges(values=values)
