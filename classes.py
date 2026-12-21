"""
Main Classes for Kanban tracker.
"""

from dataclasses import dataclass
from datetime import datetime

from enums import Priority, Status
from errors import ValidationError
from rules import validate_transition


def _check_text(value: str, field_name: str) -> None:
    if not value.strip():
        raise ValidationError(f"{field_name} should not be blank")


@dataclass(frozen=True)
class User:
    id: int
    name: str

    def __post_init__(self) -> None:
        _check_text(self.name, "User name")


@dataclass(frozen=True)
class Project:
    id: int
    title: str
    owner_id: int

    def __post_init__(self) -> None:
        _check_text(self.title, "Project title")


@dataclass
class Task:
    id: int
    project_id: int
    title: str
    description: str = ""
    assignee_id: int | None = None
    priority: Priority = Priority.LOW
    status: Status = Status.TODO

    def __post_init__(self) -> None:
        _check_text(self.title, "Task name")
        if not isinstance(self.priority, Priority):
            raise ValidationError("Priority should be a Priority value")
        if not isinstance(self.status, Status):
            raise ValidationError("Status should be a Status value")

    def move_to(self, new_status: Status) -> None:
        """Проверить переход и изменить статус этой задачи в памяти."""
        validate_transition(self.status, new_status)
        self.status = new_status


@dataclass(frozen=True)
class Comment:
    id: int
    task_id: int
    author_id: int
    text: str
    created_at: datetime

    def __post_init__(self) -> None:
        _check_text(self.text, "Comment text")

@dataclass(frozen=True)
class TaskFilters:
    # Фильтры задач по полям

    project_id: int | None = None
    assignee_id: int | None = None
    status: Status | None = None