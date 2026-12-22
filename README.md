# Kanban Task Tracker

A small-team task tracker built with Python and SQLite. Users can create projects, assign tasks, change their priority and status, and leave comments. Data remains available after the application stops.

The application has two interfaces:

- **CLI:** terminal commands with simple JSON or coloured table output.
- **HTTP API:** requests through FastAPI, with interactive Swagger documentation at `/docs`.

Both interfaces call the same application service and use the same SQLite database when started from the repository root with the default settings.

## Features

- Create users, projects and tasks.
- Add project members; only the project owner can add members.
- Assign or unassign tasks; the assignee must belong to the project.
- Change task priority: `low`, `medium`, `high`.
- Move tasks between `todo`, `in_progress` and `done` using explicit transition rules.
- Filter tasks by project, assignee and status.
- Add and read task comments.
- Restrict project access to its owner and members.
- Reject duplicate project names for the same owner, ignoring case and surrounding whitespace.
- Persist data in SQLite and test behaviour with pytest.

This are no authorisation implemented. Users are selected by ID; there is no password-based authentication.

## Requirements and installation

Python **3.12** is required (`>=3.12,<3.13`). The commands below target macOS and Linux and must be run from the repository root.

```bash
git clone https://github.com/fleur-roar/kanban-tracker-project.git
cd kanban-tracker-project
python3 --version
```

If `python3` is not Python 3.12, select/install Python 3.12 before continuing.

Install uv if it is not already available, then install the locked application and development dependencies:

```bash
python3 -m pip install uv
python3 -m uv sync --locked
```

The project environment is created in `.venv`. The remaining examples use its interpreter directly, so they do not depend on terminal activation or on uv being installed inside `.venv`.

If you already activated a project environment that does not contain uv, run `deactivate` before the setup commands, or use your existing system-level `uv` installation.

## Start the application

### CLI

Create missing database tables and display command help:

```bash
.venv/bin/python cli.py db init
.venv/bin/python cli.py --help
```

Initialisation does not erase existing records.

Create a user and list users:

```bash
.venv/bin/python cli.py user add --name "Alice"
.venv/bin/python cli.py --format table user list
```

### HTTP API

In a separate terminal, from the same directory:

```bash
.venv/bin/python -m uvicorn api:create_app --factory --reload
```

Open <http://127.0.0.1:8000/docs>. Expand an operation, select **Try it out**, enter the values and select **Execute**. For protected operations, enter the selected user's ID in `x-user-id`.

For a quick read-only check, open <http://127.0.0.1:8000/users>. A JSON list, including an empty list `[]`, is a successful response.

Keep the server terminal running and use another terminal for CLI commands. Stop the server with **Ctrl+C**. `--reload` is a development convenience, not a production deployment setting.

Swagger's standard assets are loaded from a CDN, so its page needs internet access to render. The local API itself and the automated tests do not require an external service.

## Example workflow and demonstration data

Run this example once on a new database. It creates demo records through the CLI. On an existing database, inspect the returned IDs and substitute them below; **IDs are not guaranteed to start at 1**. Do not rerun these commands as a reset: most creation commands will create additional records.

If Alice was already created above, reuse her ID instead of creating her again.

```bash
.venv/bin/python cli.py user add --name "Bob"
.venv/bin/python cli.py --actor 1 project add --title "Homework review"
.venv/bin/python cli.py --actor 1 project member add 1 --user 2
.venv/bin/python cli.py --actor 1 task add --project 1 --title "Review the homework 1" --assignee 2
.venv/bin/python cli.py --actor 2 task move 1 --status in_progress
.venv/bin/python cli.py --actor 2 comment add 1 --text "Review completed"
.venv/bin/python cli.py --actor 2 task move 1 --status done
.venv/bin/python cli.py --actor 1 --format table task list --project 1
```

Here user `1` is Alice, user `2` is Bob, project `1` is the project just created and task `1` is the new task. Use the actual IDs from your responses.

To see the same task through the API, execute `GET /tasks` in Swagger with Alice's or Bob's ID in `x-user-id`.

## Tests

Run all automated tests:

```bash
.venv/bin/python -m pytest -q
```

Run only the domain-rule tests or the HTTP interface tests:

```bash
.venv/bin/python -m pytest tests/test_task.py -q
.venv/bin/python -m pytest tests/test_api.py -q
```

Tests cover validation, permissions, transitions, filters, comment isolation, transactions, persistence and both interfaces. Integration tests use temporary databases, not the working database. Starting Uvicorn is not required for API tests.

## Project structure

| File or directory | Responsibility |
|---|---|
| `classes.py` | User, Project, Task, Comment and TaskFilters models |
| `enums.py` | Allowed status and priority values |
| `rules.py` | Allowed status transitions |
| `errors.py` | Application exception types |
| `ports.py` | Storage protocol used by the service |
| `service.py` | Application operations and access checks |
| `sqlite_storage.py` | SQLite reads, writes and transactions |
| `schema.sql` | Tables, foreign keys, checks and indexes |
| `cli.py` | Argument parsing and CLI operations |
| `cli_output.py` | Coloured terminal tables |
| `api.py` | HTTP endpoints, request validation and error responses |
| `tests/` | Unit, integration and interface tests and their helpers |
| `pyproject.toml`, `uv.lock` | Python requirement, dependencies and locked versions |
| `DOCUMENTATION.md` | Architecture, command/API reference, testing and bug investigation |

## Data and configuration

The default database is **`data/kanban.sqlite3`**, relative to the current working directory. Always start both interfaces from the repository root to share this database.

The CLI supports a different database using `--db`:

```bash
.venv/bin/python cli.py --db data/cli-check.sqlite3 db init
```

That creates a separate database. The default API will not see its records. For programmatic tests, `create_app(path)` accepts an explicit database path.

No application-specific environment variables are currently required or read. The application does not automatically load `.env`. `.env.example` documents this explicitly. Do not commit `.venv`, database files or secrets.

## Limitations of the project

The core interfaces and tests are implemented. The current source layout is a flat set of modules launched from the repository root; it is not yet a complete distributable application package.

No login/password verification, task deletion, task-title editing, deadlines, tags, search, pagination or change history is implemented. Project-name uniqueness is checked by the service, not by a database unique constraint. Existing duplicate projects are not automatically merged or deleted. Static-check configuration, automated GitHub checks and a documented profiler measurement remain to be completed. 

