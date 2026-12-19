# Backend — Phase 1

Python 3.12, FastAPI, synchronous SQLAlchemy/psycopg, PostgreSQL 17 and Alembic.
Only `GET /health` is implemented. Domain tables arrive in Phase 2.
The initial migration deliberately establishes only Alembic's revision baseline.

## Local setup

Install Python 3.12, [uv](https://docs.astral.sh/uv/getting-started/installation/)
and [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/).
Start Docker Desktop and complete its first-launch setup. No paid API is needed.
On this Mac Docker was installed without system-wide command links to avoid requiring
an administrator password. In Docker Desktop's settings, select installation of CLI
tools for the current user and follow its PATH instructions. This Mac now has the
user CLI links installed; if your terminal cannot find `docker`, run
`export PATH="$HOME/.docker/bin:$PATH"` (add this line to `~/.zshrc` to persist it).
If `docker compose` is
not yet available, the bundled executable is
`/Applications/Docker.app/Contents/Resources/cli-plugins/docker-compose`; use it in
place of `docker compose` below. The bundled Docker CLI is
`/Applications/Docker.app/Contents/Resources/bin/docker`.
From the repository root:

```sh
docker compose up -d --wait db
cd backend
cp .env.example .env
uv sync --locked
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If uv was bootstrapped inside the project's environment, use `.venv/bin/uv`
in place of `uv`. A fresh checkout can install uv normally using its linked instructions.
The root Compose file is shared infrastructure; all Python code and settings live here.
Compose contains development-only credentials and binds PostgreSQL to loopback.
Do not use these credentials for deployment. Keep `.env` out of Git.

In another terminal:

```sh
curl -i http://127.0.0.1:8000/health
curl -i -H 'Origin: http://localhost:3000' http://127.0.0.1:8000/health
```

Interactive implemented API documentation: <http://127.0.0.1:8000/docs>.
Future API contract and examples: [../docs/api-contract.md](../docs/api-contract.md).

## Configuration

`backend/.env` is loaded regardless of the working directory; environment variables override it.
`DATABASE_URL` is required. Use a `postgresql+psycopg://` connection URL.
`CORS_ORIGINS` is a JSON array of exact origins, for example
`["http://localhost:3000","http://127.0.0.1:3000"]`. Credentials are disabled.
`LOG_LEVEL` defaults to `INFO`. Logs include request ID, path, status and duration;
database credentials and exception text are omitted. Do not enable SQL echo with secrets.

`/health` checks PostgreSQL with `SELECT 1`: HTTP 200 if connected, HTTP 503 if
unavailable. It is a readiness check, not a migration or ingestion freshness check.
The API can start while the database is down, enabling a useful health response.
No automatic migrations run on startup. Run Alembic explicitly.

## Checks

From `backend/`:

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run alembic current
uv run alembic check
```

Unit smoke tests stub the database check and never use live network services.
For a real database check, start Compose, run migrations and call `/health` as above.

To verify a clean migration without deleting the development volume, create a
separate temporary database from the repository root:

```sh
docker compose exec -T db createdb -U news news_bias_phase1_check
cd backend
DATABASE_URL=postgresql+psycopg://news:news_local@127.0.0.1:5432/news_bias_phase1_check uv run alembic upgrade head
DATABASE_URL=postgresql+psycopg://news:news_local@127.0.0.1:5432/news_bias_phase1_check uv run alembic current
DATABASE_URL=postgresql+psycopg://news:news_local@127.0.0.1:5432/news_bias_phase1_check uv run alembic downgrade base
DATABASE_URL=postgresql+psycopg://news:news_local@127.0.0.1:5432/news_bias_phase1_check uv run alembic upgrade head
cd ..
docker compose exec -T db dropdb -U news news_bias_phase1_check
```

Use `docker compose stop db` to stop PostgreSQL while preserving data. Future schema
changes use `uv run alembic revision --autogenerate -m "description"`; review generated
migrations before applying them. No ingestion, ratings or analysis runs in Phase 1.
