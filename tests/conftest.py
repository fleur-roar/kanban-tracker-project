"""pytest сам находит эти заготовки и передаёт их тестам по имени."""

from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from ports import Storage
from service import TrackerService
from sqlite_storage import SQLiteStorage

from tests.fakes import MemoryStorage

NOW = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture(params=["memory", "sqlite"])
def storage(
    request: pytest.FixtureRequest,
    tmp_path: Path,
) -> Generator[Storage, None, None]:
    """Каждый тест выполняется на двух хранилищах с независимыми данными."""
    if request.param == "memory":
        yield MemoryStorage()
    else:
        database = SQLiteStorage(tmp_path / "test.sqlite3")
        try:
            database.initialize()
            yield database
        finally:
            database.close()


@pytest.fixture
def service(storage: Storage) -> TrackerService:
    """Владелец 1, участник 2, посторонний 3, проект 1 и задача 1."""
    result = TrackerService(storage, clock=lambda: NOW)
    for name in ("Owner", "Member", "Outsider"):
        result.create_user(name)
    result.create_project(1, "Project")
    result.add_member(1, 1, 2)
    result.create_task(1, 1, "Task")
    return result
