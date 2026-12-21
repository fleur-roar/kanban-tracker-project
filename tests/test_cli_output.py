"""Таблицы — только оформление; правила сервиса проверяются отдельно."""

from io import StringIO
from pathlib import Path

from rich.console import Console

from classes import Task
from cli_output import print_table
from enums import Priority, Status
from tests.test_cli import run


def test_table_preserves_text_and_has_no_ansi_when_redirected() -> None:
    stream = StringIO()
    console = Console(file=stream, width=180, force_terminal=False)
    task = Task(1, 1, "[red]Текст[/red]", priority=Priority.HIGH, status=Status.DONE)
    print_table([task], console)
    output = stream.getvalue()
    assert "[red]Текст[/red]" in output
    assert "Высокий" in output
    assert "Готово" in output
    assert "Исполнитель ID" in output
    assert "\x1b[" not in output


def test_terminal_output_can_use_color() -> None:
    stream = StringIO()
    console = Console(
        file=stream,
        width=180,
        force_terminal=True,
        color_system="standard",
        no_color=False,
    )
    print_table(Task(1, 1, "Task", status=Status.IN_PROGRESS), console)
    output = stream.getvalue()
    assert "В работе" in output
    assert "\x1b[" in output


def test_empty_table_is_understandable() -> None:
    stream = StringIO()
    print_table([], Console(file=stream, force_terminal=False))
    assert "Записей пока нет." in stream.getvalue()


def test_cli_accepts_table_option(tmp_path: Path) -> None:
    database = tmp_path / "table.sqlite3"
    assert run(database, "db", "init").returncode == 0
    assert run(database, "user", "add", "--name", "Anna").returncode == 0
    result = run(database, "--format", "table", "user", "list")
    assert result.returncode == 0, result.stderr
    assert "Имя" in result.stdout
    assert "Anna" in result.stdout
    assert "\x1b[" not in result.stdout
