"""Второй интерфейс: HTTP API. Открой /docs, чтобы отправлять запросы."""

import logging
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel

from classes import Comment, Project, Task, TaskFilters, User
from enums import Priority, Status
from errors import (
    InvalidTransitionError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from service import TrackerService
from sqlite_storage import SQLiteStorage


class UserInput(BaseModel):
    name: str


class ProjectInput(BaseModel):
    title: str


class MemberInput(BaseModel):
    user_id: int


class TaskInput(BaseModel):
    title: str
    description: str = ""
    assignee_id: int | None = None
    priority: Priority = Priority.LOW


class AssignmentInput(BaseModel):
    assignee_id: int | None


class StatusInput(BaseModel):
    status: Status


class PriorityInput(BaseModel):
    priority: Priority


class CommentInput(BaseModel):
    text: str


def create_app(path: Path | None = None) -> FastAPI:
    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    db = path if path is not None else Path("data/kanban.sqlite3")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # При запуске создаём только отсутствующие таблицы. Данные не удаляем.
        storage = SQLiteStorage(db)
        try:
            storage.initialize()
        finally:
            storage.close()
        yield

    app = FastAPI(title="Учебный Kanban", version="0.1.0", lifespan=lifespan)

    @app.get("/", include_in_schema=False)
    def documentation() -> RedirectResponse:
        return RedirectResponse("/docs")

    def service() -> Iterator[TrackerService]:
        # Отдельное соединение для каждого запроса, закрытое даже при ошибке.
        storage = SQLiteStorage(db)
        try:
            yield TrackerService(storage)
        finally:
            storage.close()

    def actor(x_user_id: int = Header(description="ID выбранного пользователя")) -> int:
        return x_user_id

    async def expected_error(request: Request, error: Exception) -> JSONResponse:
        code = 422
        if isinstance(error, NotFoundError):
            code = 404
        elif isinstance(error, PermissionDeniedError):
            code = 403
        elif isinstance(error, InvalidTransitionError):
            code = 409
        logging.getLogger(__name__).warning(
            "request_rejected path=%s type=%s",
            request.url.path,
            type(error).__name__,
        )
        return JSONResponse(status_code=code, content={"detail": str(error)})

    for error_type in (
        ValidationError,
        InvalidTransitionError,
        NotFoundError,
        PermissionDeniedError,
    ):
        app.add_exception_handler(error_type, expected_error)

    @app.exception_handler(sqlite3.Error)
    async def storage_error(request: Request, error: sqlite3.Error) -> JSONResponse:
        logging.getLogger(__name__).error(
            "storage_failure path=%s",
            request.url.path,
            exc_info=(type(error), error, error.__traceback__),
        )
        return JSONResponse(status_code=500, content={"detail": "Ошибка хранилища"})

    @app.post("/users", status_code=201)
    def add_user(body: UserInput, svc: TrackerService = Depends(service)) -> User:
        return svc.create_user(body.name)

    @app.get("/users")
    def users(svc: TrackerService = Depends(service)) -> list[User]:
        return svc.list_users()

    @app.post("/projects", status_code=201)
    def add_project(
        body: ProjectInput,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> Project:
        return svc.create_project(who, body.title)

    @app.get("/projects")
    def projects(
        who: int = Depends(actor), svc: TrackerService = Depends(service)
    ) -> list[Project]:
        return svc.list_projects(who)

    @app.post("/projects/{project_id}/members")
    def add_member(
        project_id: int,
        body: MemberInput,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> dict[str, bool]:
        svc.add_member(who, project_id, body.user_id)
        return {"ok": True}

    @app.get("/projects/{project_id}/members")
    def members(
        project_id: int,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> list[User]:
        return svc.list_members(who, project_id)

    @app.post("/projects/{project_id}/tasks", status_code=201)
    def add_task(
        project_id: int,
        body: TaskInput,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> Task:
        return svc.create_task(
            who,
            project_id,
            body.title,
            body.description,
            body.assignee_id,
            body.priority,
        )

    @app.get("/tasks")
    def tasks(
        project_id: int | None = None,
        assignee_id: int | None = None,
        status: Status | None = None,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> list[Task]:
        return svc.list_tasks(who, TaskFilters(project_id, assignee_id, status))

    @app.get("/tasks/{task_id}")
    def task(
        task_id: int,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> Task:
        return svc.get_task(who, task_id)

    @app.patch("/tasks/{task_id}/assignee")
    def assign(
        task_id: int,
        body: AssignmentInput,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> Task:
        return svc.assign_task(who, task_id, body.assignee_id)

    @app.patch("/tasks/{task_id}/status")
    def move(
        task_id: int,
        body: StatusInput,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> Task:
        return svc.move_task(who, task_id, body.status)

    @app.patch("/tasks/{task_id}/priority")
    def priority(
        task_id: int,
        body: PriorityInput,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> Task:
        return svc.change_priority(who, task_id, body.priority)

    @app.post("/tasks/{task_id}/comments", status_code=201)
    def add_comment(
        task_id: int,
        body: CommentInput,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> Comment:
        return svc.add_comment(who, task_id, body.text)

    @app.get("/tasks/{task_id}/comments")
    def comments(
        task_id: int,
        who: int = Depends(actor),
        svc: TrackerService = Depends(service),
    ) -> list[Comment]:
        return svc.list_comments(who, task_id)

    return app
