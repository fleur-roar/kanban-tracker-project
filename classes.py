"""
Main Classes for Kanban tracker.
"""

from dataclasses import dataclass
from datetime import datetime

from .enums import Priority, Status


def _check_text(value: str, field_name: str) -> None:
    if not value.strip():
        raise ValueError(f"{field_name} should not be blank")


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


@dataclass(frozen=True)
class Task:

    id: int
    project_id: int
    title: str
    description: str = ""
    assignee_id: int | None = None
    priority: Priority = Priority.MEDIUM
    status: Status = Status.TODO

    def __post_init__(self) -> None:
        _check_text(self.title, "Task name")
        if not isinstance(self.priority, Priority):
            raise ValueError("Priority should be one of set vriants")
        if not isinstance(self.status, Status):
            raise ValueError("Status should be one of set vriants")


@dataclass(frozen=True)
class Comment:

    id: int
    task_id: int
    author_id: int
    text: str
    created_at: datetime

    def __post_init__(self) -> None:
        _check_text(self.text, "СComment text")
