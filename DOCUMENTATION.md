# Technical documentation

## Architecture

```mermaid
flowchart TD
    Terminal[Terminal command] --> CLI[cli.py]
    Browser[Swagger UI in the browser] -->|HTTP request| API[api.py]
    CLI --> Service[TrackerService in service.py]
    API --> Service
    Service --> Models[Models in classes.py]
    Models --> Rules[Transitions in rules.py]
    Models --> Enums[Status and Priority in enums.py]
    Service --> Storage[SQLiteStorage]
    Storage --> DB[(SQLite database)]
    Schema[schema.sql] -->|initialisation| DB
    Port[Storage Protocol in ports.py] -.-> Service
    Port -.-> Storage
```

The CLI and API translate user input into service calls. The service coordinates operations, checks project access and validates related records. Models and rules enforce domain conditions. The storage layer handles persistence.

Swagger is a client for the API, not a separate implementation of the task rules. Both interfaces return the result of the same service methods. HTTP responses use JSON; the CLI can use JSON or tables.

### Example: moving a task

1. A client submits `PATCH /tasks/1/status` with `{"status":"in_progress"}` and `X-User-Id: 2`.
2. FastAPI validates the request against `StatusInput`. The ID is passed to the endpoint as the acting user.
3. The endpoint calls `TrackerService.move_task(2, 1, Status.IN_PROGRESS)`.
4. The service opens a transaction, loads the user and task, and checks access to its project.
5. `Task.move_to` calls `validate_transition`, then changes the existing object's `status`.
6. `save_task` writes the change to SQLite. Successful completion commits the transaction.
7. FastAPI serialises the returned task into JSON. Swagger displays the response.

A rejected transition raises `InvalidTransitionError` before changing the status. The API reports HTTP 409. The CLI reports a readable error on stderr and exits unsuccessfully.

## Models and domain rules

| Model | Main fields and responsibility |
|---|---|
| `User` | `id`, `name`; nonblank name |
| `Project` | `id`, `title`, `owner_id`; nonblank title |
| `Task` | `id`, `project_id`, `title`, `description`, `assignee_id`, `priority`, `status`; validated status changes |
| `Comment` | `id`, `task_id`, `author_id`, `text`, `created_at`; nonblank text |
| `TaskFilters` | Optional project, assignee and status criteria |

`User`, `Project`, `Comment` and `TaskFilters` are frozen dataclasses. `Task` is mutable because its assignee, status and priority change during a workflow. Dataclasses provide generated initialisers and field-based equality.

`move_to` changes the same Task object and returns `None`. Two variables referring to that object see the same change. A different Task object is unaffected. Objects loaded from storage are separate from the persisted records: changing an object does not save it automatically.

Comments are separate records linked by `task_id`, not a shared mutable list on Task. Tests verify that comments for one task do not appear on another task.

### Statuses and transitions

An Enum answers “which values exist?”; the transition table answers “which moves are allowed?”

| Current status | Allowed next statuses |
|---|---|
| `todo` | `in_progress` |
| `in_progress` | `todo`, `done` |
| `done` | `todo`, `in_progress` |

Moving to the current status is rejected. Moving directly from `todo` to `done` is rejected. The default status is `todo`; the default priority is `low`.

Priorities are `low`, `medium` and `high`.

### Access rules

- Any caller can create or list users in this educational mode.
- An existing user can create a project and becomes its owner.
- The owner can add existing users as members.
- The owner and members can read the project and create or update its tasks and comments.
- A task assignee must be the owner or a member of that project.
- Outsiders cannot access the project's protected operations. General lists hide projects and tasks they cannot access.

These are authorisation rules. Authentication is not implemented: a caller can select another user's ID. `--actor` in the CLI and `X-User-Id` in the API identify the selected test user, not a verified identity. This is appropriate for the permitted local course scope, not an authenticated public service.

### Unique project names

For one owner, project names are compared using `title.strip().casefold()`. Surrounding whitespace and case differences do not create a distinct project. Different owners may use the same name. Interior whitespace and arbitrary Unicode normalisation are not changed.

The check is part of `TrackerService.create_project`, so both interfaces apply it. It is not a unique constraint in the database; direct storage/SQL writes bypass this service rule.

## Storage and resource management

`Storage` in `ports.py` is a Protocol describing methods the service needs. `SQLiteStorage` implements those methods without needing to inherit from the Protocol. Tests can pass `MemoryStorage` instead. This is composition and structural typing.

The SQLite schema contains users, projects, project members, tasks and comments. Foreign keys are enabled on each connection. SQL statements use parameters for user-supplied values. The `comments(task_id, id)` index supports comment retrieval for a task.

`transaction()` is a context manager built with a generator and `@contextmanager`. It starts `BEGIN IMMEDIATE`, yields control to the service, and commits on success or rolls back on failure. SQLite serialises these write transactions; under contention, operations can still fail after the configured connection timeout rather than wait indefinitely.

Database rollback does not rewind a Python object already modified in memory. The storage tests distinguish these two kinds of state.

The CLI closes its connection in `finally`. The API initialises missing tables during startup and creates/closes a separate storage connection for each request through a dependency. The API lifespan uses `@asynccontextmanager`: code before `yield` prepares the application, and the context remains active while the server is running.

Initialisation uses `CREATE TABLE IF NOT EXISTS`, which preserves records but is not a schema migration system. Back up the database before future schema changes. The database file must remain on disk for data to survive restarts.

## CLI reference

Use the interpreter in the project environment. Common options must appear **before** the command group:

```bash
.venv/bin/python cli.py --db data/kanban.sqlite3 --actor 1 --format table task list
```

`--db` defaults to `data/kanban.sqlite3`; `--format` defaults to `json`. The following table lists command arguments to append after `cli.py` and any common options. IDs are examples, not fixed values.

| Command arguments | Purpose |
|---|---|
| `--help` | Display help |
| `db init` | Create missing tables |
| `user add --name "Alice"` | Create a user |
| `user list` | List users |
| `project add --title "Homework"` | Create a project owned by the actor |
| `project list` | List accessible projects |
| `project member add 1 --user 2` | Add user 2 to project 1, as owner |
| `project member list 1` | List project 1's owner and members |
| `task add --project 1 --title "Review" --description "Chapter 1" --assignee 2 --priority high` | Create a task; description, assignee and priority are optional |
| `task show 1` | Read task 1 |
| `task list --project 1 --assignee 2 --status done` | Combine optional filters with AND |
| `task assign 1 --assignee 2` | Assign task 1 |
| `task assign 1 --unassign` | Clear the assignee |
| `task move 1 --status in_progress` | Change status |
| `task priority 1 --priority high` | Change priority |
| `comment add 1 --text "Reviewed"` | Add a comment to task 1 |
| `comment list 1` | Read comments on task 1 |

All project/task/comment commands require `--actor`. Users and database initialisation do not. Repeating creation commands creates new records, except that a duplicate project name for the same owner is rejected.

Rich renders the table output. The selected status and priority are coloured when supported by the terminal. Values are rendered as literal text rather than interpreted as Rich markup. Logs go to stderr separately from JSON/table output. Expected application errors return exit code 1; argparse rejects invalid command syntax with exit code 2.

## HTTP reference

Start the server from the repository root:

```bash
.venv/bin/python -m uvicorn api:create_app --factory --reload
```

`/` redirects to `/docs`. `/openapi.json` exposes the machine-readable API specification.

Pass `X-User-Id` for all project, task and comment operations. Swagger displays it as the `x-user-id` input. User creation/listing does not need it.

| Method | Path | Body or query example |
|---|---|---|
| POST | `/users` | `{"name":"Alice"}` |
| GET | `/users` | — |
| POST | `/projects` | `{"title":"Homework"}` |
| GET | `/projects` | — |
| POST | `/projects/{project_id}/members` | `{"user_id":2}` |
| GET | `/projects/{project_id}/members` | — |
| POST | `/projects/{project_id}/tasks` | `{"title":"Review","description":"Chapter 1","assignee_id":2,"priority":"low"}` |
| GET | `/tasks` | Optional `project_id`, `assignee_id`, `status` query parameters |
| GET | `/tasks/{task_id}` | — |
| PATCH | `/tasks/{task_id}/assignee` | `{"assignee_id":2}` or `{"assignee_id":null}` |
| PATCH | `/tasks/{task_id}/status` | `{"status":"in_progress"}` |
| PATCH | `/tasks/{task_id}/priority` | `{"priority":"high"}` |
| POST | `/tasks/{task_id}/comments` | `{"text":"Reviewed"}` |
| GET | `/tasks/{task_id}/comments` | — |

Task creation defaults to an empty description, no assignee and low priority when those fields are omitted. New tasks start in `todo`.

For example, with the server running and the IDs present:

```bash
curl --max-time 10 -H "X-User-Id: 1" "http://127.0.0.1:8000/tasks?project_id=1"
curl --max-time 10 -X PATCH http://127.0.0.1:8000/tasks/1/status -H "X-User-Id: 2" -H "Content-Type: application/json" -d '{"status":"in_progress"}'
```

Successful reads/updates generally return 200. User, project, task and comment creation return 201. Expected error mappings:

| Error | HTTP status |
|---|---|
| Missing user/project/task | 404 |
| Access denied | 403 |
| Forbidden status transition | 409 |
| Invalid input, blank text, invalid assignee membership or duplicate project title | 422 |
| SQLite failure | 500 with a generic storage error |

FastAPI also reports malformed request data as 422. Domain errors use a `detail` message; framework validation errors may contain a list of details. Expected rejections are logged at warning level; API storage failures are logged at error level. Service operation events use info logging. The CLI's storage traceback is logged at debug level, while its user-facing error stays concise.

## Testing strategy

| Test module | Scope |
|---|---|
| `test_task.py` | Defaults, blank text, transitions, invalid status values, independent objects |
| `test_service.py` | Successful operations, access, assignees, filters, comments and project-name uniqueness |
| `test_storage.py` | Transaction rollback, explicit saving, object-vs-database state and foreign keys |
| `test_workflow.py` | Full workflow followed by closing and reopening storage |
| `test_cli.py` | Real subprocess CLI workflow, help, argument errors and rejected operations |
| `test_api.py` | HTTP workflow, validation/access errors, CLI interoperability and reopening the application |
| `test_cli_output.py` | Tables, colours, literal text and redirected output |

`conftest.py` prepares users, a project and a task. Many service tests run once against MemoryStorage and once against temporary SQLite. The service accepts a clock callable, allowing tests to use a fixed timestamp. The fake storage copies mutable models and restores snapshots when a transaction fails.

CLI tests use subprocess timeouts. API tests use FastAPI's TestClient in process and do not call an external server. No working database is used by these tests.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest tests/test_service.py -k "duplicate_project or different_owners" -v
.venv/bin/python -m pytest tests/test_task.py -k status_transitions -v
```

Test counts can change as checks are added. Use the actual output of a fresh run in the presentation. A previously observed Starlette warning concerns the TestClient httpx adapter; it is a dependency deprecation warning, not a failed test. It is not suppressed by project configuration.

### Validation snapshot

During preparation of these documents, the current local suite completed with **98 passed, 1 warning in 27.12 seconds**. The warning was the Starlette TestClient/httpx deprecation described above. Tests ran with bytecode caching and pytest's cache provider disabled for this tooling session; the standard user command remains `.venv/bin/python -m pytest -q`. This result covers the local source revision and is not evidence of a GitHub Actions run or of a clean-clone installation.

## Investigated bug: duplicate projects after repeated submission

**Observed behaviour:** submitting project creation twice produced two projects with the same title and different IDs for one owner.

**Cause:** `create_project` validated the user and created a new record each time. It did not check whether that owner already had a project with an equivalent title.

**Decision:** project names must be unique per owner after trimming surrounding whitespace and case-folding. Different owners may use the same title. This is a new domain rule, not a general HTTP idempotency implementation.

**Change:** inside the existing service transaction, construct and validate the Project, inspect existing projects, and raise ValidationError on a match before inserting. SQLiteStorage starts `BEGIN IMMEDIATE`, so service-based concurrent write transactions cannot both perform this check on the same initial state and then insert the same name. Contention can still result in a timeout; there is no database uniqueness constraint or retry policy.

**Regression tests:** `test_duplicate_project_is_rejected` checks exact, case-varied and whitespace-varied titles and verifies that the project list did not change. `test_different_owners_can_use_same_project_title` checks that the rule does not incorrectly prohibit another owner's project. The shared fixture runs these on both storage implementations.

**Limitations:** existing duplicates are not removed. Direct SQL or storage calls can bypass the service check. Other creation operations do not implement request idempotency. The regression tests cover repeated submissions, not a concurrent-load benchmark.

**Lesson:** a rule shared by CLI and HTTP belongs in the service, not only in a page's button handling.

## Course topics in this code

| Topic | Concrete example and design reason |
|---|---|
| Object model and OOP | Dataclasses model records; mutable Task encapsulates a status-changing operation; frozen models avoid unintended field reassignment |
| References and equality | `move_to` changes the same Task; dataclass equality compares fields; loading from storage creates independent objects |
| Composition and polymorphism | TrackerService receives a Storage Protocol implementation; tests substitute MemoryStorage |
| Collections | Lists hold query results, sets represent membership, a dictionary of frozensets holds allowed transitions |
| Generators/context managers | Storage transaction and API dependencies delimit resource lifetimes using yield and cleanup |
| Decorators | `@dataclass`, `@contextmanager`, `@asynccontextmanager`, FastAPI routes and pytest fixtures express concrete responsibilities |
| Modules | Domain, service, storage and interfaces are separate files; CLI execution is guarded and API creation is explicit |
| Dependencies | Python version and runtime/dev dependencies are declared in pyproject.toml; uv.lock records resolved versions |
| Typing | Public models and methods have annotations; a configured project-wide type check remains pending |
| Exceptions | Validation, missing records, permissions and transitions have distinct error types |
| Logging | Service events and interface diagnostics use logging, with CLI logs separated from its stdout result |
| Testing | Unit tests isolate rules; integration/interface tests use temporary storage and controlled input |
| Git | Repository history records changes; reviewed PR and release tag need final verification before submission |

Deep class inheritance, background workers and custom iterator classes are not necessary for this scope. Standard containers, generators and composed services cover the required operations without additional abstractions.

Current task filtering scans loaded tasks in Python: the task pass is O(T), with additional project/member-access work. Duplicate-title detection scans projects, O(P). These choices are understandable for small datasets; SQL filtering and indexes should be considered only after measuring a relevant workload.

## Presentation and live demonstration

Prepare users and project membership in advance using the README example. Record the actual IDs. Use `data/kanban.sqlite3` in both interfaces.

Suggested seven slides: purpose; architecture; models/rules and course topics; testing; duplicate-project bug; profiling/tooling results once measured; results and limitations. Allow about six minutes for slides and four for the demonstration. Rehearse the time needed by the tests.

Demonstration sequence:

1. Create a new task through the CLI and note its ID.
2. Read it through `GET /tasks` in Swagger.
3. Attempt `todo → done`; show the 409 response and unchanged task.
4. Move it to `in_progress`, add a comment and move it to `done` through the API.
5. Read the updated task through the CLI.
6. Stop and restart the API, then retrieve the task and comment again.
7. Run pytest and show the actual result. Show static checks once they have been configured and run.

Keep screenshots or a short recording as backup. Be ready to trace `move_task` through the interface, service, model, rule and storage, and explain the regression test for duplicate projects.

## Completion checklist

Implemented locally: the core domain, CLI, HTTP API, SQLite storage, automated tests and the duplicate-project fix. This documentation does not claim that a clean clone has been tested or that every course deliverable is complete.

Before submission:

- Configure and run mypy or pyright, a linter and a formatter; document justified exceptions.
- Add GitHub Actions for tests and static checks on push/pull request.
- Create a reproducible profiler run with a stated dataset size, command, result and conclusion. No profiler measurements are claimed here.
- Finalise the requested package structure and entry points. The current setuptools module list is partial, and the source-root launch documented here does not establish standalone wheel support.
- Verify the demonstration-data procedure; an automated seed loader is not currently included.
- Confirm source code, tests, dependency files and these documents are tracked on GitHub.
- Verify installation and commands from a clean clone.
- Complete a reviewed pull request (documented self-review is acceptable for an individual project) and create the final version tag.
- Finish the slides and rehearse the live demo, clearly separating implemented features from plans.

`.env.example` is intentionally comments-only because this version does not consume application environment variables. Do not introduce a fake variable or imply that editing `.env` changes the database path.
