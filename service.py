"""Действия, которые можно выполнять"""

import logging
from collections.abc import Callable
from datetime import UTC, datetime

from enums import Priority, Status
from errors import NotFoundError, PermissionDeniedError, ValidationError
from classes import Comment, Project, Task, TaskFilters, User
from ports import Storage

logger = logging.getLogger(__name__)


def utc_now() -> datetime:
    return datetime.now(UTC)


class TrackerService:

    def __init__(
        self,
        storage: Storage,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.storage = storage
        self.clock = clock

    def _user(self, user_id: int) -> User:
        user = self.storage.get_user(user_id)
        if user is None:
            raise NotFoundError(f"Пользователь {user_id} не найден")
        return user

    def _project(self, project_id: int) -> Project:
        project = self.storage.get_project(project_id)
        if project is None:
            raise NotFoundError(f"Проект {project_id} не найден")
        return project

    def _has_access(self, actor_id: int, project: Project) -> bool:
        return actor_id == project.owner_id or actor_id in self.storage.member_ids(
            project.id
        )

    def _access(self, actor_id: int, project_id: int) -> Project:
        self._user(actor_id)
        project = self._project(project_id)
        if not self._has_access(actor_id, project):
            raise PermissionDeniedError("Нет доступа к проекту")
        return project

    def _task(self, actor_id: int, task_id: int) -> Task:
        self._user(actor_id)
        task = self.storage.get_task(task_id)
        if task is None:
            raise NotFoundError(f"Задача {task_id} не найдена")
        self._access(actor_id, task.project_id)
        return task

    def _assignee(self, project: Project, user_id: int | None) -> None:
        if user_id is not None:
            self._user(user_id)
            if not self._has_access(user_id, project):
                raise ValidationError("Исполнитель не входит в проект")

    def create_user(self, name: str) -> User:
        with self.storage.transaction():
            result = self.storage.add_user(User(0, name.strip()))
        logger.info("user_created id=%s", result.id)
        return result

    def list_users(self) -> list[User]:
        with self.storage.transaction():
            return self.storage.list_users()

    def create_project(self, actor_id: int, title: str) -> Project:
        with self.storage.transaction():
            self._user(actor_id)

            # Создаём объект: он также проверит, что название не пустое
            project = Project(0, title.strip(), actor_id)

            for existing in self.storage.list_projects():
                same_owner = existing.owner_id == actor_id
                same_title = (
                    existing.title.strip().casefold()
                    == project.title.casefold()
                )

                if same_owner and same_title:
                    raise ValidationError(
                        "У вас уже есть проект с таким названием"
                    )

            result = self.storage.add_project(project)

        logger.info("project_created id=%s actor=%s", result.id, actor_id)
        return result

    def list_projects(self, actor_id: int) -> list[Project]:
        with self.storage.transaction():
            self._user(actor_id)
            return [
                p for p in self.storage.list_projects() if self._has_access(actor_id, p)
            ]

    def add_member(self, actor_id: int, project_id: int, user_id: int) -> None:
        with self.storage.transaction():
            project = self._access(actor_id, project_id)
            if project.owner_id != actor_id:
                raise PermissionDeniedError("Только владелец добавляет участников")
            self._user(user_id)
            self.storage.add_member(project_id, user_id)
        logger.info("member_added project=%s user=%s", project_id, user_id)

    def list_members(self, actor_id: int, project_id: int) -> list[User]:
        with self.storage.transaction():
            project = self._access(actor_id, project_id)
            ids = self.storage.member_ids(project_id) | {project.owner_id}
            return [self._user(key) for key in sorted(ids)]

    def create_task(
        self,
        actor_id: int,
        project_id: int,
        title: str,
        description: str = "",
        assignee_id: int | None = None,
        priority: Priority = Priority.LOW,
    ) -> Task:
        with self.storage.transaction():
            project = self._access(actor_id, project_id)
            self._assignee(project, assignee_id)
            task = Task(
                0, project_id, title.strip(), description, assignee_id, priority
            )
            result = self.storage.add_task(task)
        logger.info("task_created id=%s actor=%s", result.id, actor_id)
        return result

    def get_task(self, actor_id: int, task_id: int) -> Task:
        with self.storage.transaction():
            return self._task(actor_id, task_id)

    def assign_task(self, actor_id: int, task_id: int, assignee_id: int | None) -> Task:
        with self.storage.transaction():
            task = self._task(actor_id, task_id)
            self._assignee(self._project(task.project_id), assignee_id)
            task.assignee_id = assignee_id
            self.storage.save_task(task)
        logger.info("task_assigned id=%s actor=%s", task_id, actor_id)
        return task

    def move_task(self, actor_id: int, task_id: int, status: Status) -> Task:
        with self.storage.transaction():
            task = self._task(actor_id, task_id)
            task.move_to(status)
            self.storage.save_task(task)
        logger.info("task_moved id=%s status=%s actor=%s", task_id, status, actor_id)
        return task

    def change_priority(self, actor_id: int, task_id: int, priority: Priority) -> Task:
        with self.storage.transaction():
            task = self._task(actor_id, task_id)
            if not isinstance(priority, Priority):
                raise ValidationError("Неизвестный приоритет")
            task.priority = priority
            self.storage.save_task(task)
        logger.info("task_priority_changed id=%s actor=%s", task_id, actor_id)
        return task

    def list_tasks(
        self, actor_id: int, filters: TaskFilters | None = None
    ) -> list[Task]:
        filters = filters if filters is not None else TaskFilters()
        with self.storage.transaction():
            self._user(actor_id)
            if filters.project_id is not None:
                self._access(actor_id, filters.project_id)
            accessible = {
                p.id
                for p in self.storage.list_projects()
                if self._has_access(actor_id, p)
            }
            return [
                t
                for t in self.storage.list_tasks()
                if t.project_id in accessible
                and (filters.project_id is None or t.project_id == filters.project_id)
                and (
                    filters.assignee_id is None or t.assignee_id == filters.assignee_id
                )
                and (filters.status is None or t.status == filters.status)
            ]

    def add_comment(self, actor_id: int, task_id: int, text: str) -> Comment:
        with self.storage.transaction():
            self._task(actor_id, task_id)
            result = self.storage.add_comment(
                Comment(0, task_id, actor_id, text.strip(), self.clock())
            )
        logger.info(
            "comment_added id=%s task=%s actor=%s", result.id, task_id, actor_id
        )
        return result

    def list_comments(self, actor_id: int, task_id: int) -> list[Comment]:
        with self.storage.transaction():
            self._task(actor_id, task_id)
            return self.storage.list_comments(task_id)
