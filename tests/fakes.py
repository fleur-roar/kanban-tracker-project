"""Подмена SQLite. Task копируется на границе хранения: нужна явная запись."""

from collections.abc import Generator
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace

from classes import Comment, Project, Task, User


class MemoryStorage:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}
        self.projects: dict[int, Project] = {}
        self.tasks: dict[int, Task] = {}
        self.comments: dict[int, Comment] = {}
        self.members: set[tuple[int, int]] = set()

    @contextmanager
    def transaction(self) -> Generator[None, None, None]:
        snapshot = deepcopy(
            (self.users, self.projects, self.tasks, self.comments, self.members)
        )
        try:
            yield
        except BaseException:
            (self.users, self.projects, self.tasks, self.comments, self.members) = (
                snapshot
            )
            raise

    def get_user(self, user_id: int) -> User | None:
        return self.users.get(user_id)

    def add_user(self, user: User) -> User:
        result = replace(user, id=len(self.users) + 1)
        self.users[result.id] = result
        return result

    def list_users(self) -> list[User]:
        return list(self.users.values())

    def get_project(self, project_id: int) -> Project | None:
        return self.projects.get(project_id)

    def add_project(self, project: Project) -> Project:
        result = replace(project, id=len(self.projects) + 1)
        self.projects[result.id] = result
        return result

    def list_projects(self) -> list[Project]:
        return list(self.projects.values())

    def add_member(self, project_id: int, user_id: int) -> None:
        self.members.add((project_id, user_id))

    def member_ids(self, project_id: int) -> set[int]:
        return {u for p, u in self.members if p == project_id}

    def get_task(self, task_id: int) -> Task | None:
        task = self.tasks.get(task_id)
        return replace(task) if task is not None else None

    def add_task(self, task: Task) -> Task:
        result = replace(task, id=len(self.tasks) + 1)
        self.tasks[result.id] = replace(result)
        return result

    def save_task(self, task: Task) -> None:
        self.tasks[task.id] = replace(task)

    def list_tasks(self) -> list[Task]:
        return [replace(task) for task in self.tasks.values()]

    def add_comment(self, comment: Comment) -> Comment:
        result = replace(comment, id=len(self.comments) + 1)
        self.comments[result.id] = result
        return result

    def list_comments(self, task_id: int) -> list[Comment]:
        return [c for c in self.comments.values() if c.task_id == task_id]
