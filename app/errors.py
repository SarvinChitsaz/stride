from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.validation import FieldError, TaskValidationError

VALIDATION_DETAIL = "Some fields are invalid."
SERVER_ERROR_DETAIL = "Something went wrong on the server. Please try again."

logger = logging.getLogger("stride")


def _field_name(loc: tuple) -> str:
    parts = [str(p) for p in loc if p not in ("body", "path", "query")]
    return ".".join(parts) if parts else "body"


def _translate(error: dict) -> FieldError:
    kind = error.get("type", "")
    field = _field_name(tuple(error.get("loc", ())))

    if kind == "extra_forbidden":
        return FieldError(
            field, "unknown_field", f"Field '{field}' is not allowed; the server sets this value."
        )
    if kind == "string_type":
        return FieldError(field, "invalid_type", f"'{field}' must be text.")
    if kind == "json_invalid":
        return FieldError("body", "invalid_json", "The request body is not valid JSON.")
    if kind == "missing" and field == "body":
        return FieldError("body", "body_required", "The request body is missing.")
    if kind in ("model_attributes_type", "dict_type"):
        return FieldError("body", "invalid_body", "The request body must be a JSON object.")
    if kind == "int_parsing":
        return FieldError(field, "invalid_type", f"'{field}' must be an integer.")
    return FieldError(field, "invalid_input", "Invalid value.")


def _error_response(status_code: int, detail: str, errors: list[FieldError]) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "errors": [e.to_dict() for e in errors]},
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(TaskValidationError)
    async def _task_validation(_: Request, exc: TaskValidationError) -> JSONResponse:
        return _error_response(422, VALIDATION_DETAIL, exc.errors)

    @app.exception_handler(RequestValidationError)
    async def _request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [_translate(e) for e in exc.errors()]
        return _error_response(422, VALIDATION_DETAIL, errors)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Error"
        if exc.status_code == 404 and detail == "Not Found":
            detail = "The requested path was not found."
        return JSONResponse(status_code=exc.status_code, content={"detail": detail, "errors": []})

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(status_code=500, content={"detail": SERVER_ERROR_DETAIL, "errors": []})
