"""Оформление результата CLI. Здесь нет правил задач или запросов к базе."""

from dataclasses import fields, is_dataclass
from datetime import datetime

from rich.console import Console
from rich.table import Table
from rich.text import Text

from enums import Priority, Status

LABELS = {
    "id": "ID",
    "name": "Имя",
    "title": "Название",
    "project_id": "Проект ID",
    "owner_id": "Владелец ID",
    "description": "Описание",
    "assignee_id": "Исполнитель ID",
    "priority": "Приоритет",
    "status": "Статус",
    "task_id": "Задача ID",
    "author_id": "Автор ID",
    "text": "Комментарий",
    "created_at": "Дата",
    "ok": "Выполнено",
}
STATUS_STYLES = {
    Status.TODO: ("К работе", "cyan"),
    Status.IN_PROGRESS: ("В работе", "yellow"),
    Status.DONE: ("Готово", "green"),
}
PRIORITY_STYLES = {
    Priority.LOW: ("Низкий", "blue"),
    Priority.MEDIUM: ("Средний", "yellow"),
    Priority.HIGH: ("Высокий", "bold red"),
}


def _cell(value: object) -> Text:
    # Text показывает пользовательский текст буквально, без обработки Rich-разметки.
    if isinstance(value, Status):
        label, style = STATUS_STYLES[value]
        return Text(label, style=style)
    if isinstance(value, Priority):
        label, style = PRIORITY_STYLES[value]
        return Text(label, style=style)
    if value is None:
        return Text("—", style="dim")
    if isinstance(value, bool):
        return Text("Да" if value else "Нет")
    if isinstance(value, datetime):
        return Text(value.isoformat(timespec="minutes"))
    return Text(str(value))


def print_table(result: object, console: Console | None = None) -> None:
    """Показать объект или список объектов; Console можно подменить в тесте."""
    console = console if console is not None else Console()
    items = result if isinstance(result, list) else [result]
    if not items:
        console.print("Записей пока нет.", style="dim")
        return

    rows: list[dict[str, object]] = []
    for item in items:
        if is_dataclass(item) and not isinstance(item, type):
            rows.append(
                {field.name: getattr(item, field.name) for field in fields(item)}
            )
        elif isinstance(item, dict):
            rows.append(item)
        else:
            console.print(Text(str(item)))
            return

    columns = list(rows[0])
    table = Table(header_style="bold magenta", border_style="dim", show_lines=True)
    for key in columns:
        table.add_column(LABELS.get(key, key), overflow="fold")
    for row in rows:
        table.add_row(*(_cell(row.get(key)) for key in columns))
    console.print(table)
