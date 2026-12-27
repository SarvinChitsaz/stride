from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app import __version__
from app.database import Database
from app.repository import TaskRepository
from app.schemas import ErrorOut, HealthOut, TaskCreate, TaskOut, TaskUpdate
from app.validation import validate_new_task, validate_task_update

router = APIRouter(prefix="/api")

TASK_NOT_FOUND = "No task with this ID was found."


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=TASK_NOT_FOUND)


def get_repository(request: Request) -> TaskRepository:
    return request.app.state.repository


def get_database(request: Request) -> Database:
    return request.app.state.database


@router.post(
    "/tasks",
    response_model=TaskOut,
    status_code=status.HTTP_201_CREATED,
    responses={422: {"model": ErrorOut, "description": "Invalid input"}},
    summary="Add a task (PBI-01)",
)
def create_task(
    payload: TaskCreate,
    response: Response,
    repo: TaskRepository = Depends(get_repository),
) -> dict:
    data = validate_new_task(payload.title, payload.description, payload.priority)
    task = repo.add(data)
    response.headers["Location"] = f"/api/tasks/{task.id}"
    return task.to_dict()


@router.get("/tasks", response_model=list[TaskOut], summary="List tasks, newest first (PBI-04)")
def list_tasks(repo: TaskRepository = Depends(get_repository)) -> list[dict]:
    return [t.to_dict() for t in repo.list_all()]


@router.get(
    "/tasks/{task_id}",
    response_model=TaskOut,
    responses={404: {"model": ErrorOut, "description": "Task not found"}},
    summary="Get one task by id",
)
def get_task(task_id: int, repo: TaskRepository = Depends(get_repository)) -> dict:
    task = repo.get(task_id)
    if task is None:
        raise _not_found()
    return task.to_dict()


@router.patch(
    "/tasks/{task_id}",
    response_model=TaskOut,
    responses={
        404: {"model": ErrorOut, "description": "Task not found"},
        422: {"model": ErrorOut, "description": "Invalid input"},
    },
    summary="Edit a task or change its status or priority (PBI-07, PBI-08, CR-1)",
)
def update_task(task_id: int, payload: TaskUpdate, repo: TaskRepository = Depends(get_repository)) -> dict:
    changes = validate_task_update(payload.model_dump(exclude_unset=True))
    task = repo.update(task_id, changes)
    if task is None:
        raise _not_found()
    return task.to_dict()


@router.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={404: {"model": ErrorOut, "description": "Task not found"}},
    summary="Delete a task permanently (PBI-09)",
)
def delete_task(task_id: int, repo: TaskRepository = Depends(get_repository)) -> Response:
    if not repo.delete(task_id):
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/health", response_model=HealthOut, summary="Liveness and database check")
def health(db: Database = Depends(get_database)) -> dict:
    if not db.is_healthy():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="The database is not available."
        )
    return {"status": "ok", "version": __version__, "schema_version": db.schema_version()}
