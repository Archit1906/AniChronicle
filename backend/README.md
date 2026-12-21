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


## Local metadata proof (Phase 3.3)

Default provider is disabled. No data is persisted; the development-only routes
do not enable the public catalogue. The decision register documents approved
scope, coverage evidence, limitations, and denied/pending candidates:
../docs/providers/decision-register.md.

For the optional **live local-only Wikidata** adapter in Windows PowerShell,
from the backend directory, stop any previous API process and run:

```powershell
uv sync --locked
$env:APP_ENV="local"
$env:DEV_FIXTURE_MODE="false"
$env:METADATA_PROVIDER="wikidata"
$env:METADATA_LIVE_ENABLED="true"
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

For Bash, set the same variables using `export NAME=value`. Use only a single
local worker, no external exposure. Open http://127.0.0.1:8000/docs and try:

- GET /v1/dev/metadata/provider
- GET /v1/dev/metadata/search?q=Solo%20Leveling&media_type=manhwa
- GET /v1/dev/metadata/titles/wikidata/manhwa/Q106588507

For synthetic development instead, stop the API, set METADATA_PROVIDER=fixture,
DEV_FIXTURE_MODE=true and METADATA_LIVE_ENABLED=false, then restart the server.
Try search q=Lantern and detail /v1/dev/metadata/titles/fixture/anime/lantern-s1.
Fixture data is explicitly fictional and can exercise chapter labels, unknown
totals and relations. A live provider is never selected in test/preview/prod.

To disable, stop the API and set METADATA_PROVIDER=none, METADATA_LIVE_ENABLED=false,
DEV_FIXTURE_MODE=false; restart. No migration or DB reseed is required for 3.3.
The current frontend remains the Phase 3 foundation status page.
