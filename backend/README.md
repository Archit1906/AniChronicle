# Backend workspace

Python 3.12 / uv 0.13.15. Install `uv sync --locked`. Start local PostgreSQL with
`docker compose up -d --wait`, copy .env.example to .env, run
`uv run alembic upgrade head`. The migration role is separate from the
restricted application role. Do not apply the local bootstrap SQL to Supabase.
Auth provisioning, including the foreign key/link to auth.users, is Phase 3.4.

Run `uv run uvicorn app.main:app --reload --port 8000`. No private domain
endpoints are enabled; the transaction helper requires a verified UUID subject
provided by future auth code, never a user-supplied body/header.

## Tests
```sh
uv run ruff check app scripts migrations tests
uv run ruff format --check app scripts migrations tests
uv run mypy app
uv run python -m pytest -q
```

Without TEST_DATABASE_URL the PostgreSQL tests are skipped, not reported as
verified. For a clean disposable local database, run migrations then set
APP_ENV=test and DEV_FIXTURE_MODE=true in the current shell and execute:
`uv run python scripts/seed_dev.py`. Set TEST_DATABASE_URL to the restricted
ani_app connection URL for that database, then rerun pytest. The script
strictly requires a local migration role and explicit fixture opt-in;
it seeds fictional accounts/titles. The integration tests roll back their
own writes; fixture installation is idempotent. CI uses an isolated service
database. Never run fixtures against production or real user records.

Settings in .env are for convenience locally. Keep MIGRATION_DATABASE_URL
outside the API runtime environment in a deployed system. Never commit .env.
Migrations are forward-only; back up and rehearse restore before structural
changes. Do not rerun generation or edit an already-shared applied revision.
Hosted role creation, auth/RLS provisioning and real account tests remain pending.
