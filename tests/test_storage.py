"""Проверяем запись, откат и независимость объектов от сохранённых данных."""

import sqlite3
from pathlib import Path

import pytest
from classes import Project, Task, User
from enums import Status
from ports import Storage
from service import TrackerService
from sqlite_storage import SQLiteStorage


def test_transaction_rolls_back_all_changes(storage: Storage) -> None:
    with pytest.raises(RuntimeError), storage.transaction():
        user = storage.add_user(User(0, "Not saved"))
        storage.add_project(Project(0, "Not saved", user.id))
        raise RuntimeError("Ошибка после записи")
    assert storage.list_users() == []
    assert storage.list_projects() == []


def test_task_requires_explicit_save(service: TrackerService) -> None:
    created = service.create_task(1, 1, "New")
    created.move_to(Status.IN_PROGRESS)
    assert service.get_task(1, created.id).status is Status.TODO

    task = service.get_task(1, 1)
    task.move_to(Status.IN_PROGRESS)
    assert service.get_task(1, 1).status is Status.TODO

    with service.storage.transaction():
        service.storage.save_task(task)
    task.move_to(Status.DONE)
    assert service.get_task(1, 1).status is Status.IN_PROGRESS

    listed = service.list_tasks(1)[0]
    listed.move_to(Status.DONE)
    assert service.get_task(1, 1).status is Status.IN_PROGRESS


def test_rollback_restores_database_not_local_object(service: TrackerService) -> None:
    task = service.get_task(1, 1)
    with pytest.raises(RuntimeError), service.storage.transaction():
        task.move_to(Status.IN_PROGRESS)
        service.storage.save_task(task)
        raise RuntimeError("Ошибка после обновления")
    assert service.get_task(1, 1).status is Status.TODO
    assert task.status is Status.IN_PROGRESS


def test_sqlite_rejects_nonexistent_foreign_key(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "test.sqlite3")
    try:
        storage.initialize()
        with pytest.raises(sqlite3.IntegrityError), storage.transaction():
            storage.add_task(Task(0, 999, "No project"))
        assert storage.list_tasks() == []
    finally:
        storage.close()
