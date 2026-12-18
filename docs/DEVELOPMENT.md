# Development

You need Python 3.12, [uv](https://docs.astral.sh/uv/) and Node.js 24.

## Run

Start the API in `backend`. It uses a local SQLite file.

```sh
uv sync
uv run alembic upgrade head
COOKIE_SECURE=false uv run uvicorn app.main:app --reload
```

Start the site in `frontend`, then open <http://localhost:3000>. It forwards API calls to port 8000.

```sh
npm ci
npm run dev
```

In PowerShell, set the variable first: `$env:COOKIE_SECURE = "false"`.

## Check

In `backend`:

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest --cov=app
uv run pip-audit
```

Set `TEST_DATABASE_URL` to run the tests on PostgreSQL. **The tests delete everything in that database.**

In `frontend`:

```sh
npm run lint
npm run format:check
npm run typecheck
npm test
npm run build
npm run e2e
```

The end-to-end tests start the API with the built site, so build first. They need `npx playwright install chromium` once. Set `E2E_PYTHON` to the Python of the backend environment, such as `../backend/.venv/bin/python`.

| Variable | Meaning |
|---|---|
| `E2E_BASE_URL` | Test a server that is already running |
| `E2E_CHANNEL` | Use an installed browser, such as `chrome` |

## Change the database

Edit `backend/app/models.py`, then create and read the migration:

```sh
uv run alembic revision --autogenerate -m "Describe the change"
```

A test fails when the models and the migrations differ.

## Project paths on Windows

Some tools fail in very long folder paths. Clone the repository into a short one, such as `C:\code`.
