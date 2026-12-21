"""Сценарий demo.py, проверенный автоматически на временной базе."""

from datetime import UTC, datetime
from pathlib import Path

from enums import Priority, Status
from service import TrackerService
from sqlite_storage import SQLiteStorage


def test_workflow_survives_reopening_database(tmp_path: Path) -> None:
    path = tmp_path / "workflow.sqlite3"
    now = datetime(2026, 1, 1, tzinfo=UTC)
    storage = SQLiteStorage(path)
    try:
        storage.initialize()
        service = TrackerService(storage, clock=lambda: now)
        owner = service.create_user("Алиса")
        member = service.create_user("Борис")
        project = service.create_project(owner.id, "Учебный проект")
        service.add_member(owner.id, project.id, member.id)
        task = service.create_task(owner.id, project.id, "Проверить работу")
        other = service.create_task(owner.id, project.id, "Другая задача")
        service.assign_task(owner.id, task.id, member.id)
        service.change_priority(member.id, task.id, Priority.HIGH)
        service.move_task(member.id, task.id, Status.IN_PROGRESS)
        comment = service.add_comment(member.id, task.id, "Работа проверена")
        service.move_task(member.id, task.id, Status.DONE)
    finally:
        storage.close()

    # Новое соединение: данные читаются из файла, не из старого объекта Task.
    storage = SQLiteStorage(path)
    try:
        storage.initialize()  # Повторный init не удаляет записи.
        service = TrackerService(storage)
        saved = service.get_task(owner.id, task.id)
        assert saved.status is Status.DONE
        assert saved.assignee_id == member.id
        assert saved.priority is Priority.HIGH
        assert saved.title == "Проверить работу"
        assert service.list_comments(owner.id, task.id) == [comment]
        assert comment.author_id == member.id
        assert comment.created_at == now
        assert service.list_comments(owner.id, other.id) == []
        assert [u.id for u in service.list_members(owner.id, project.id)] == [
            owner.id,
            member.id,
        ]
    finally:
        storage.close()
