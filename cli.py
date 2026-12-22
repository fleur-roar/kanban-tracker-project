"""CLI на создавать пользователей + проекты + задачи + изменять их + таблицы красивые"""

import argparse
import json
import logging
import sqlite3
import sys
from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path

from classes import TaskFilters
from enums import Priority, Status
from errors import (
    InvalidTransitionError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from service import TrackerService
from sqlite_storage import SQLiteStorage


def _json_default(value: object) -> object:
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Не поддерживается JSON: {type(value)}")


def parser() -> argparse.ArgumentParser:
    # Доступные команды
    root = argparse.ArgumentParser(description="Kanban для мини проектов")
    root.add_argument(
        "--db",
        type=Path,
        default=Path("data/kanban.sqlite3"),
        help="Путь к базе SQLite",
    )
    root.add_argument("--actor", type=int, help="ID выбранного пользователя")
    root.add_argument(
        "--format",
        choices=("json", "table"),
        default="json",
        help="По умолчанию JSON, но можно посмотреть цветную табличку",
    )
    groups = root.add_subparsers(dest="group", required=True)

    db = groups.add_parser("db").add_subparsers(dest="action", required=True)
    db.add_parser("init", help="Создать таблицы")

    users = groups.add_parser("user").add_subparsers(dest="action", required=True)
    users.add_parser("add").add_argument("--name", required=True)
    users.add_parser("list")

    projects = groups.add_parser("project").add_subparsers(dest="action", required=True)
    projects.add_parser("add").add_argument("--title", required=True)
    projects.add_parser("list")
    member = projects.add_parser("member").add_subparsers(
        dest="member_action", required=True
    )
    add_member = member.add_parser("add")
    add_member.add_argument("project_id", type=int)
    add_member.add_argument("--user", type=int, required=True)
    member.add_parser("list").add_argument("project_id", type=int)

    tasks = groups.add_parser("task").add_subparsers(dest="action", required=True)
    add = tasks.add_parser("add")
    add.add_argument("--project", type=int, required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--description", default="")
    add.add_argument("--assignee", type=int)
    add.add_argument("--priority", choices=list(Priority), default=Priority.LOW)
    tasks.add_parser("show").add_argument("task_id", type=int)
    listing = tasks.add_parser("list")
    listing.add_argument("--project", type=int)
    listing.add_argument("--assignee", type=int)
    listing.add_argument("--status", choices=list(Status))
    assign = tasks.add_parser("assign")
    assign.add_argument("task_id", type=int)
    choice = assign.add_mutually_exclusive_group(required=True)
    choice.add_argument("--assignee", type=int)
    choice.add_argument("--unassign", action="store_true")
    move = tasks.add_parser("move")
    move.add_argument("task_id", type=int)
    move.add_argument("--status", choices=list(Status), required=True)
    priority = tasks.add_parser("priority")
    priority.add_argument("task_id", type=int)
    priority.add_argument("--priority", choices=list(Priority), required=True)

    comments = groups.add_parser("comment").add_subparsers(dest="action", required=True)
    add_comment = comments.add_parser("add")
    add_comment.add_argument("task_id", type=int)
    add_comment.add_argument("--text", required=True)
    comments.add_parser("list").add_argument("task_id", type=int)
    return root


def dispatch(service: TrackerService, args: argparse.Namespace) -> object:
    # Вызвать готовый сервис
    if args.group == "user":
        return (
            service.create_user(args.name)
            if args.action == "add"
            else service.list_users()
        )
    if args.actor is None:
        raise ValidationError("Укажи --actor ID перед названием команды")
    actor = int(args.actor)
    match (args.group, args.action):
        case ("project", "add"):
            return service.create_project(actor, args.title)
        case ("project", "list"):
            return service.list_projects(actor)
        case ("project", "member"):
            if args.member_action == "add":
                service.add_member(actor, args.project_id, args.user)
                return {"ok": True}
            return service.list_members(actor, args.project_id)
        case ("task", "add"):
            return service.create_task(
                actor,
                args.project,
                args.title,
                args.description,
                args.assignee,
                Priority(args.priority),
            )
        case ("task", "show"):
            return service.get_task(actor, args.task_id)
        case ("task", "list"):
            return service.list_tasks(
                actor,
                TaskFilters(
                    args.project,
                    args.assignee,
                    Status(args.status) if args.status else None,
                ),
            )
        case ("task", "assign"):
            return service.assign_task(actor, args.task_id, args.assignee)
        case ("task", "move"):
            return service.move_task(actor, args.task_id, Status(args.status))
        case ("task", "priority"):
            return service.change_priority(actor, args.task_id, Priority(args.priority))
        case ("comment", "add"):
            return service.add_comment(actor, args.task_id, args.text)
        case ("comment", "list"):
            return service.list_comments(actor, args.task_id)
    raise ValidationError("Неизвестная команда")


def main(argv: list[str] | None = None) -> None:
    args = parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    try:
        storage = SQLiteStorage(args.db)
        try:
            if args.group == "db":
                storage.initialize()
                print(f"База готова: {args.db.resolve()}")
                return
            service = TrackerService(storage)
            result = dispatch(service, args)
            if args.format == "table":
                # Загружаем оформление только для таблиц
                from cli_output import print_table

                print_table(result)
            else:
                print(
                    json.dumps(
                        result,
                        default=_json_default,
                        ensure_ascii=False,
                        indent=2,
                    )
                )
        finally:
            storage.close()
    except (
        ValidationError,
        InvalidTransitionError,
        NotFoundError,
        PermissionDeniedError,
    ) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        raise SystemExit(1) from None
    except (sqlite3.Error, OSError):
        logging.getLogger(__name__).debug("storage_failure", exc_info=True)
        print(
            "Ошибка хранилища! Проверьте путь, schema.sql и выполните db init",
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
