from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api import router
from app.config import STATIC_DIR, Settings
from app.database import Database
from app.errors import register_error_handlers
from app.repository import TaskRepository

_DOCS_PREFIXES = ("/docs", "/redoc", "/openapi.json")
_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


def create_app(db_path: Path | str | None = None) -> FastAPI:
    database = Database(db_path if db_path is not None else Settings.from_env().db_path)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        database.initialize()
        yield

    app = FastAPI(
        title="Stride API",
        version=__version__,
        description="Task management API for the Software Engineering course project.",
        lifespan=lifespan,
    )
    app.state.database = database
    app.state.repository = TaskRepository(database)

    register_error_handlers(app)
    app.include_router(router)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if not request.url.path.startswith(_DOCS_PREFIXES):
            response.headers["Content-Security-Policy"] = _CSP
        return response

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app


app = create_app()
