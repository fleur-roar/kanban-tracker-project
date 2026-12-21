"""Локальные проверки CLI. Каждый запуск использует отдельный процесс."""

import json
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]


def run(database: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(PROJECT / "cli.py"), "--db", str(database), *args],
        cwd=PROJECT,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


def test_help_and_invalid_arguments(tmp_path: Path) -> None:
    database = tmp_path / "test.sqlite3"
    assert run(database, "--help").returncode == 0
    assert run(database, "task", "--help").returncode == 0
    assert run(database, "db", "--help").returncode == 0
    assert run(database, "unknown").returncode == 2
    assert run(database, "task", "move", "1", "--status", "wrong").returncode == 2
    assert not database.exists()


def test_full_workflow(tmp_path: Path) -> None:
    database = tmp_path / "test.sqlite3"

    def ok(*args: str) -> subprocess.CompletedProcess[str]:
        result = run(database, *args)
        assert result.returncode == 0, result.stderr
        return result

    ok("db", "init")
    ok("db", "init")
    for name in ("Owner", "Member"):
        ok("user", "add", "--name", name)
    assert len(json.loads(ok("user", "list").stdout)) == 2
    owner = ("--actor", "1")
    member = ("--actor", "2")
    ok(*owner, "project", "add", "--title", "Project")
    ok(*owner, "project", "member", "add", "1", "--user", "2")
    assert len(json.loads(ok(*member, "project", "list").stdout)) == 1
    assert len(json.loads(ok(*owner, "project", "member", "list", "1").stdout)) == 2
    task = json.loads(
        ok(*owner, "task", "add", "--project", "1", "--title", "Task").stdout
    )
    assert task["priority"] == "low"
    ok(*owner, "task", "assign", "1", "--assignee", "2")
    ok(*member, "task", "priority", "1", "--priority", "high")
    ok(*member, "task", "move", "1", "--status", "in_progress")
    ok(*member, "comment", "add", "1", "--text", "Ready")
    ok(*member, "task", "move", "1", "--status", "done")
    tasks = json.loads(
        ok(
            *owner,
            "task",
            "list",
            "--project",
            "1",
            "--assignee",
            "2",
            "--status",
            "done",
        ).stdout
    )
    assert len(tasks) == 1
    assert tasks[0]["priority"] == "high"
    comments = json.loads(ok(*owner, "comment", "list", "1").stdout)
    assert comments[0]["text"] == "Ready"
    assert comments[0]["author_id"] == 2
    ok(*member, "task", "move", "1", "--status", "todo")
    ok(*owner, "task", "assign", "1", "--unassign")
    task = json.loads(ok(*owner, "task", "show", "1").stdout)
    assert task["assignee_id"] is None
    assert task["status"] == "todo"


def test_rejected_operations_do_not_change_task(tmp_path: Path) -> None:
    database = tmp_path / "test.sqlite3"
    assert run(database, "db", "init").returncode == 0
    for name in ("Owner", "Outsider"):
        assert run(database, "user", "add", "--name", name).returncode == 0
    assert (
        run(database, "--actor", "1", "project", "add", "--title", "P").returncode == 0
    )
    assert (
        run(
            database, "--actor", "1", "task", "add", "--project", "1", "--title", "T"
        ).returncode
        == 0
    )
    for args in (
        ("task", "list"),
        ("--actor", "1", "task", "assign", "1", "--assignee", "999"),
        ("--actor", "1", "task", "assign", "1", "--assignee", "2"),
        ("--actor", "1", "task", "move", "1", "--status", "done"),
        ("--actor", "2", "task", "move", "1", "--status", "in_progress"),
        ("--actor", "1", "task", "add", "--project", "1", "--title", " "),
    ):
        result = run(database, *args)
        assert result.returncode == 1
        assert "Ошибка:" in result.stderr
        assert "Traceback" not in result.stderr
    result = run(database, "--actor", "1", "task", "show", "1")
    task = json.loads(result.stdout)
    assert task["status"] == "todo"
    assert task["assignee_id"] is None
