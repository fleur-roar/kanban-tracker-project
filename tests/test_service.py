from datetime import UTC, datetime

import pytest
from classes import TaskFilters
from enums import Priority, Status
from errors import (
    InvalidTransitionError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from service import TrackerService

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_workflow(service: TrackerService) -> None:
    assert service.assign_task(1, 1, 2).assignee_id == 2
    assert service.change_priority(2, 1, Priority.HIGH).priority is Priority.HIGH
    service.move_task(2, 1, Status.IN_PROGRESS)
    comment = service.add_comment(2, 1, " Done soon ")
    assert comment.text == "Done soon"
    assert comment.created_at == NOW
    assert service.move_task(2, 1, Status.DONE).status is Status.DONE
    assert service.move_task(2, 1, Status.TODO).status is Status.TODO
    assert service.assign_task(1, 1, None).assignee_id is None


@pytest.mark.parametrize(
    "operation",
    [
        "create",
        "assign",
        "move",
        "priority",
        "comment",
        "read",
        "comments",
        "members",
    ],
)
def test_outsider_cannot_read_or_modify(
    service: TrackerService, operation: str
) -> None:
    actions = {
        "create": lambda: service.create_task(3, 1, "Intrusion"),
        "assign": lambda: service.assign_task(3, 1, 3),
        "move": lambda: service.move_task(3, 1, Status.IN_PROGRESS),
        "priority": lambda: service.change_priority(3, 1, Priority.HIGH),
        "comment": lambda: service.add_comment(3, 1, "Intrusion"),
        "read": lambda: service.get_task(3, 1),
        "comments": lambda: service.list_comments(3, 1),
        "members": lambda: service.list_members(3, 1),
    }
    with pytest.raises(PermissionDeniedError):
        actions[operation]()
    assert service.get_task(1, 1).status is Status.TODO
    assert len(service.list_tasks(1)) == 1
    assert service.list_comments(1, 1) == []


def test_membership_rules(service: TrackerService) -> None:
    with pytest.raises(PermissionDeniedError):
        service.add_member(2, 1, 3)
    with pytest.raises(NotFoundError):
        service.add_member(1, 1, 999)
    service.add_member(1, 1, 2)
    assert [u.id for u in service.list_members(1, 1)] == [1, 2]
    assert service.list_projects(3) == []


def test_unknown_and_foreign_assignee(service: TrackerService) -> None:
    with pytest.raises(NotFoundError):
        service.assign_task(1, 1, 999)
    with pytest.raises(ValidationError):
        service.assign_task(1, 1, 3)
    assert service.get_task(1, 1).assignee_id is None
    with pytest.raises(ValidationError):
        service.create_task(1, 1, "New", assignee_id=3)


def test_invalid_priority_does_not_change_saved_task(service: TrackerService) -> None:
    with pytest.raises(ValidationError):
        service.change_priority(1, 1, "bogus")  # type: ignore[arg-type]
    assert service.get_task(1, 1).priority is Priority.LOW


def test_empty_and_unknown_entities(service: TrackerService) -> None:
    with pytest.raises(ValidationError):
        service.create_user(" ")
    with pytest.raises(ValidationError):
        service.create_project(1, " ")
    with pytest.raises(ValidationError):
        service.create_task(1, 1, " ")
    with pytest.raises(ValidationError):
        service.add_comment(1, 1, " ")
    with pytest.raises(NotFoundError):
        service.create_project(999, "Project")
    with pytest.raises(NotFoundError):
        service.create_task(1, 999, "Task")
    with pytest.raises(NotFoundError):
        service.move_task(1, 999, Status.IN_PROGRESS)
    with pytest.raises(NotFoundError):
        service.list_tasks(999)
    with pytest.raises(InvalidTransitionError):
        service.move_task(1, 1, Status.DONE)


def test_comments_are_isolated(service: TrackerService) -> None:
    other = service.create_task(1, 1, "Other")
    first = service.add_comment(1, 1, "First")
    assert service.list_comments(1, other.id) == []
    second = service.add_comment(2, other.id, "Second")
    assert service.list_comments(1, 1) == [first]
    assert service.list_comments(2, other.id) == [second]


def test_filters_combine_with_and_and_hide_foreign_tasks(
    service: TrackerService,
) -> None:
    service.assign_task(1, 1, 2)
    service.move_task(2, 1, Status.IN_PROGRESS)
    service.create_task(1, 1, "Todo", assignee_id=2)
    other = service.create_project(1, "Second project")
    service.create_task(1, other.id, "Different project")
    foreign = service.create_project(3, "Private")
    service.create_task(3, foreign.id, "Hidden")
    assert len(service.list_tasks(1)) == 3
    assert len(service.list_tasks(1, TaskFilters(project_id=1))) == 2
    assert len(service.list_tasks(1, TaskFilters(assignee_id=2))) == 2
    assert [
        t.id for t in service.list_tasks(1, TaskFilters(status=Status.IN_PROGRESS))
    ] == [1]
    assert [
        t.id for t in service.list_tasks(1, TaskFilters(1, 2, Status.IN_PROGRESS))
    ] == [1]
    assert service.list_tasks(1, TaskFilters(1, 2, Status.DONE)) == []
    with pytest.raises(PermissionDeniedError):
        service.list_tasks(1, TaskFilters(project_id=foreign.id))


def test_creation_normalizes_text_and_keeps_details(service: TrackerService) -> None:
    user = service.create_user("  Alice  ")
    project = service.create_project(user.id, "  Project  ")
    task = service.create_task(
        user.id,
        project.id,
        "  Task  ",
        description="Details",
        assignee_id=user.id,
        priority=Priority.HIGH,
    )
    assert user.name == "Alice"
    assert project.title == "Project"
    assert task.title == "Task"
    assert task.description == "Details"
    assert task.assignee_id == user.id
    assert task.priority is Priority.HIGH
    assert user in service.list_users()
    assert project in service.list_projects(user.id)


@pytest.mark.parametrize(
    "operation",
    [
        "get",
        "assign",
        "priority",
        "comment",
        "comments",
        "members",
        "add_member",
    ],
)
def test_missing_entities_are_reported(service: TrackerService, operation: str) -> None:
    actions = {
        "get": lambda: service.get_task(1, 999),
        "assign": lambda: service.assign_task(1, 999, 2),
        "priority": lambda: service.change_priority(1, 999, Priority.HIGH),
        "comment": lambda: service.add_comment(1, 999, "Text"),
        "comments": lambda: service.list_comments(1, 999),
        "members": lambda: service.list_members(1, 999),
        "add_member": lambda: service.add_member(1, 999, 2),
    }
    with pytest.raises(NotFoundError):
        actions[operation]()


def test_member_can_create_task_and_owner_can_be_assignee(
    service: TrackerService,
) -> None:
    task = service.create_task(2, 1, "Member task", assignee_id=1)
    assert task.assignee_id == 1
    service.add_member(1, 1, 1)
    assert [u.id for u in service.list_members(1, 1)] == [1, 2]


def test_unknown_assignee_does_not_create_task(service: TrackerService) -> None:
    before = service.list_tasks(1)
    with pytest.raises(NotFoundError):
        service.create_task(1, 1, "New", assignee_id=999)
    assert service.list_tasks(1) == before

@pytest.mark.parametrize("title", ["Учёба", "учёба", "  Учёба  "])
def test_duplicate_project_is_rejected(
    service: TrackerService,
    title: str,
) -> None:
    service.create_project(1, "Учёба")
    before = service.list_projects(1)

    with pytest.raises(ValidationError, match="уже есть проект"):
        service.create_project(1, title)

    assert service.list_projects(1) == before


def test_different_owners_can_use_same_project_title(
    service: TrackerService,
) -> None:
    first = service.create_project(1, "Учёба")
    second = service.create_project(2, "Учёба")

    assert first.id != second.id
    assert first.owner_id != second.owner_id
