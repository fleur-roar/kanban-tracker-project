"""Проверяем HTTP-интерфейс с настоящей временной SQLite, без сетевого сервера."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import create_app
from tests.test_cli import run


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(tmp_path / "api.sqlite3")) as client:
        for name in ("Owner", "Member", "Outsider"):
            assert client.post("/users", json={"name": name}).status_code == 201
        client.headers["X-User-Id"] = "1"
        assert client.post("/projects", json={"title": "Project"}).status_code == 201
        assert (
            client.post("/projects/1/members", json={"user_id": 2}).status_code == 200
        )
        yield client


def test_interactive_api_documentation(client: TestClient) -> None:
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/docs"
    page = client.get("/docs")
    assert page.status_code == 200
    assert "SwaggerUIBundle" in page.text
    schema = client.get("/openapi.json").json()
    assert "/tasks/{task_id}/status" in schema["paths"]
    assert "/projects/{project_id}/tasks" in schema["paths"]


def test_api_workflow_and_cli_share_persistent_data(
    client: TestClient, tmp_path: Path
) -> None:
    response = client.post("/projects/1/tasks", json={"title": "Review homework"})
    assert response.status_code == 201
    task = response.json()
    assert task["status"] == "todo"
    assert task["priority"] == "low"
    assert (
        client.patch("/tasks/1/assignee", json={"assignee_id": 2}).json()["assignee_id"]
        == 2
    )
    client.headers["X-User-Id"] = "2"
    assert len(client.get("/projects").json()) == 1
    assert len(client.get("/projects/1/members").json()) == 2
    assert (
        client.patch("/tasks/1/priority", json={"priority": "high"}).json()["priority"]
        == "high"
    )
    assert (
        client.patch("/tasks/1/status", json={"status": "in_progress"}).json()["status"]
        == "in_progress"
    )
    assert client.post("/tasks/1/comments", json={"text": "Checked"}).status_code == 201
    assert (
        client.patch("/tasks/1/status", json={"status": "done"}).json()["status"]
        == "done"
    )
    filters = {"project_id": 1, "assignee_id": 2, "status": "done"}
    tasks = client.get("/tasks", params=filters).json()
    assert [t["id"] for t in tasks] == [1]
    filters["status"] = "todo"
    assert client.get("/tasks", params=filters).json() == []
    database = tmp_path / "api.sqlite3"
    # CLI — отдельный процесс, который видит изменения из браузерного API.
    result = run(database, "--actor", "2", "task", "show", "1")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "done"
    result = run(database, "--actor", "2", "task", "move", "1", "--status", "todo")
    assert result.returncode == 0, result.stderr
    assert client.get("/tasks/1").json()["status"] == "todo"
    assert (
        client.patch("/tasks/1/assignee", json={"assignee_id": None}).json()[
            "assignee_id"
        ]
        is None
    )
    # Новый экземпляр приложения открывает существующую базу без потери данных.
    with TestClient(create_app(database)) as reopened:
        reopened.headers["X-User-Id"] = "1"
        assert reopened.get("/tasks/1").json()["priority"] == "high"
        assert reopened.get("/tasks/1/comments").json()[0]["text"] == "Checked"


@pytest.mark.parametrize(
    ("actor", "path", "body", "code"),
    [
        (1, "assignee", {"assignee_id": 999}, 404),
        (1, "assignee", {"assignee_id": 3}, 422),
        (1, "status", {"status": "done"}, 409),
        (1, "status", {"status": "invalid"}, 422),
        (1, "priority", {"priority": "urgent"}, 422),
        (3, "status", {"status": "in_progress"}, 403),
    ],
)
def test_rejected_changes_preserve_task(
    client: TestClient, actor: int, path: str, body: dict[str, object], code: int
) -> None:
    original = client.post("/projects/1/tasks", json={"title": "Task"}).json()
    response = client.patch(
        f"/tasks/1/{path}", json=body, headers={"X-User-Id": str(actor)}
    )
    assert response.status_code == code
    assert "detail" in response.json()
    assert client.get("/tasks/1").json() == original


def test_blank_input_and_access_rules(client: TestClient) -> None:
    assert client.post("/users", json={"name": " "}).status_code == 422
    assert client.post("/projects", json={"title": " "}).status_code == 422
    assert client.post("/projects/1/tasks", json={"title": " "}).status_code == 422
    assert client.get("/tasks").json() == []
    assert client.post("/projects/1/tasks", json={"title": "Task"}).status_code == 201
    assert client.post("/tasks/1/comments", json={"text": " "}).status_code == 422
    client.headers["X-User-Id"] = "2"
    assert client.post("/projects/1/members", json={"user_id": 3}).status_code == 403
    client.headers["X-User-Id"] = "3"
    assert client.get("/projects").json() == []
    assert client.get("/tasks").json() == []
    assert client.get("/tasks/1").status_code == 403
    assert client.get("/tasks/1/comments").status_code == 403
    assert client.post("/tasks/1/comments", json={"text": "No"}).status_code == 403
    assert client.post("/projects/1/tasks", json={"title": "No"}).status_code == 403
    assert client.get("/tasks", params={"project_id": 1}).status_code == 403
    del client.headers["X-User-Id"]
    assert client.get("/projects").status_code == 422


def test_comments_are_isolated_between_tasks(client: TestClient) -> None:
    for title in ("First", "Second"):
        assert (
            client.post("/projects/1/tasks", json={"title": title}).status_code == 201
        )
    assert (
        client.post("/tasks/1/comments", json={"text": "Only first"}).status_code == 201
    )
    assert client.get("/tasks/1/comments").json()[0]["text"] == "Only first"
    assert client.get("/tasks/2/comments").json() == []
