import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from enums import Priority, Status
from classes import Comment, Project, Task, User


class SQLiteStorage:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path, timeout=5, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")

    def close(self) -> None:
        self.connection.close()

    def initialize(self) -> None:
        schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        self.connection.executescript(schema)

    @contextmanager
    def transaction(self) -> Generator[None, None, None]:
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.connection.commit()
        except BaseException:
            self.connection.rollback()
            raise

    def _insert(self, sql: str, values: tuple[object, ...]) -> int:
        result = self.connection.execute(sql, values)
        assert result.lastrowid is not None
        return result.lastrowid

# users

    def get_user(self, user_id: int) -> User | None:
        row = self.connection.execute(
            "SELECT id, name FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        return User(row["id"], row["name"]) if row else None

    def add_user(self, user: User) -> User:
        key = self._insert("INSERT INTO users(name) VALUES (?)", (user.name,))
        return replace(user, id=key)

    def list_users(self) -> list[User]:
        return [
            User(r["id"], r["name"])
            for r in self.connection.execute("SELECT id, name FROM users ORDER BY id")
        ]

# projects

    def get_project(self, project_id: int) -> Project | None:
        row = self.connection.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        return Project(row["id"], row["title"], row["owner_id"]) if row else None

    def add_project(self, project: Project) -> Project:
        key = self._insert(
            "INSERT INTO projects(title, owner_id) VALUES (?, ?)",
            (project.title, project.owner_id),
        )
        return replace(project, id=key)

    def list_projects(self) -> list[Project]:
        return [
            Project(r["id"], r["title"], r["owner_id"])
            for r in self.connection.execute("SELECT * FROM projects ORDER BY id")
        ]

    def add_member(self, project_id: int, user_id: int) -> None:
        self.connection.execute(
            "INSERT OR IGNORE INTO project_members VALUES (?, ?)",
            (project_id, user_id),
        )

    def member_ids(self, project_id: int) -> set[int]:
        return {
            r[0]
            for r in self.connection.execute(
                "SELECT user_id FROM project_members WHERE project_id = ?",
                (project_id,),
            )
        }

# tasks 

    @staticmethod
    def _task(row: sqlite3.Row) -> Task:
        return Task(
            row["id"],
            row["project_id"],
            row["title"],
            row["description"],
            row["assignee_id"],
            Priority(row["priority"]),
            Status(row["status"]),
        )


    def get_task(self, task_id: int) -> Task | None:
        row = self.connection.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return self._task(row) if row else None

    def add_task(self, task: Task) -> Task:
        key = self._insert(
            "INSERT INTO tasks(project_id,title,description,"
            "assignee_id,priority,status) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                task.project_id,
                task.title,
                task.description,
                task.assignee_id,
                task.priority.value,
                task.status.value,
            ),
        )
        return replace(task, id=key)

    def save_task(self, task: Task) -> None:
        self.connection.execute(
            "UPDATE tasks SET assignee_id=?, priority=?, status=? WHERE id=?",
            (task.assignee_id, task.priority.value, task.status.value, task.id),
        )

    def list_tasks(self) -> list[Task]:
        return [
            self._task(row)
            for row in self.connection.execute("SELECT * FROM tasks ORDER BY id")
        ]

# comments

    def add_comment(self, comment: Comment) -> Comment:
        key = self._insert(
            "INSERT INTO comments(task_id,author_id,text,created_at) "
            "VALUES (?, ?, ?, ?)",
            (
                comment.task_id,
                comment.author_id,
                comment.text,
                comment.created_at.isoformat(),),
        )
        return replace(comment, id=key)

    def list_comments(self, task_id: int) -> list[Comment]:
        return [
            Comment(
                r["id"],
                r["task_id"],
                r["author_id"],
                r["text"],
                datetime.fromisoformat(r["created_at"]),
            )
            for r in self.connection.execute(
                "SELECT * FROM comments WHERE task_id = ? ORDER BY id", (task_id,)
            )
        ]
    
