# Kanban Task Tracker

1) Сам проект (Tasks, Projects, Users) + (авторизация, действия с задачами, ограничения)
2) Тесты + задокументированная ошибка (начинать поздно делать проект ;)
3) Documentation
4) БД

## Два интерфейса

CLI — текстовые команды, с выводом JSON или цветной таблицы. HTTP API — запросы через интерактивную страницу `/docs`, которую создаёт FastAPI. Оба используют общий `TrackerService` и SQLite. Отдельная Kanban-страница не нужна для этого варианта.

## Запуск

Python 3.12; выполняй команды из корня репозитория. Если uv ещё не установлен: `python3 -m pip install uv`.

```bash
python3 -m uv sync --locked
python3 -m uv run python cli.py db init
python3 -m uv run python cli.py --help
python3 -m uv run uvicorn api:create_app --factory --reload
```

Открой http://127.0.0.1:8000/docs. Раскрой запрос, нажми **Try it out**, введи параметры и нажми **Execute**. Поле `x-user-id` — ID выбранного пользователя. Сервер останавливается Ctrl+C. Для оформления стандартной страницы `/docs` нужен интернет; сам API работает локально.

В другом терминале можно посмотреть те же данные. Замени `1` ID существующего пользователя:

```bash
python3 -m uv run python cli.py --format table user list
python3 -m uv run python cli.py --actor 1 --format table task list
```

Без `--format table` результат остаётся в JSON. Обе программы используют `data/kanban.sqlite3` при запуске из одной папки и без другого `--db` в CLI. API создаёт отсутствующие таблицы при старте, не удаляя данные.

Доступны создание пользователей/проектов/задач, участники проекта, назначение исполнителя, смена статуса/приоритета, фильтры и комментарии. Выбирается тестовый пользователь без пароля; права проверяются сервисом.

## Файлы и проверки

Модели — `classes.py`, значения — `enums.py`, переходы — `rules.py`, ошибки — `errors.py`, договор с хранилищем — `ports.py`, действия — `service.py`, SQLite — `sqlite_storage.py` и `schema.sql`, терминал — `cli.py`, таблицы — `cli_output.py`, HTTP — `api.py`, автоматические проверки — `tests/`.

```bash
python3 -m uv run python -m pytest -q
```

Подробные примеры запросов и порядок действий: [API_GUIDE.md](API_GUIDE.md). Оставшиеся обязательные пункты сдачи: [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md).
