"""Тестируем поведение моделей, без базы данных и интернета."""

from datetime import datetime, timezone

import pytest

from classes import Comment, Project, Task, User
from enums import Priority, Status
from errors import InvalidTransitionError, ValidationError


def test_task_defaults() -> None:
    task = Task(id=1, project_id=1, title="Review homework")
    assert task.status is Status.TODO
    assert task.priority is Priority.LOW
    assert task.assignee_id is None


@pytest.mark.parametrize("text", ["", "   ", "\n\t"])
def test_models_reject_blank_text(text: str) -> None:
    with pytest.raises(ValidationError):
        User(id=1, name=text)
    with pytest.raises(ValidationError):
        Project(id=1, title=text, owner_id=1)
    with pytest.raises(ValidationError):
        Task(id=1, project_id=1, title=text)
    with pytest.raises(ValidationError):
        Comment(
            id=1,
            task_id=1,
            author_id=1,
            text=text,
            created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )


@pytest.mark.parametrize(
    ("current", "target", "allowed"),
    [
        (Status.TODO, Status.TODO, False),
        (Status.TODO, Status.IN_PROGRESS, True),
        (Status.TODO, Status.DONE, False),
        (Status.IN_PROGRESS, Status.TODO, True),
        (Status.IN_PROGRESS, Status.IN_PROGRESS, False),
        (Status.IN_PROGRESS, Status.DONE, True),
        (Status.DONE, Status.TODO, True),
        (Status.DONE, Status.IN_PROGRESS, True),
        (Status.DONE, Status.DONE, False),
    ],
)
def test_status_transitions(
    current: Status,
    target: Status,
    allowed: bool,
) -> None:
    task = Task(id=1, project_id=7, title="Review homework", status=current)
    if allowed:
        reference = task
        result = task.move_to(target)
        assert result is None
        assert task.status is target
        assert reference is task
        assert reference.status is target
        assert task.id == 1
        assert task.project_id == 7
        assert task.title == "Review homework"
    else:
        with pytest.raises(InvalidTransitionError):
            task.move_to(target)
        assert task.status is current


def test_moving_one_task_does_not_change_another() -> None:
    first = Task(id=1, project_id=1, title="First")
    second = Task(id=2, project_id=1, title="Second")
    first.move_to(Status.IN_PROGRESS)
    assert first.status is Status.IN_PROGRESS
    assert second.status is Status.TODO


def test_unknown_status_is_rejected() -> None:
    task = Task(id=1, project_id=1, title="Review homework")
    with pytest.raises(ValidationError):
        task.move_to("finished")  # type: ignore[arg-type]

    assert task.status is Status.TODO
