# Backend workspace

Python 3.12.16 / uv 0.13.16. Install `uv sync --locked`. Start local PostgreSQL with
`docker compose up -d --wait`, copy .env.example to .env, run
`uv run alembic upgrade head`. The migration role is separate from the
restricted application role. Do not apply the local bootstrap SQL to Supabase.
Phase 3.4 implements verified Supabase identity, private profile bootstrap and
an Auth-user foreign key provisioning step for a database containing auth.users.
See [the local real Auth proof instructions](../docs/security.md).

Phase 3.5 publishes the reproducible foundation OpenAPI and separate draft
business specification in `contracts/`. Export with
`uv run python -m scripts.export_contract --pin-frontend ../frontend/contracts`.
Verify with `uv run python -m scripts.export_contract --check --pin-frontend ../frontend/contracts`.
The draft models never register routes. See [API conventions and inventory](../docs/api-contracts.md).

Run `uv run python -m scripts.run_api --port 8000` for a loopback API with a
psycopg-compatible event loop on Windows and Linux. The two private profile
endpoints require a verified UUID subject obtained from Supabase Auth. The
transaction helper checks the restricted database role and sets local scope.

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

Set `TEST_ADMIN_DATABASE_URL` only for the disposable unauthorized-role probe.
On Windows run the full async PostgreSQL suite with the psycopg-compatible
selector loop: `uv run python -c "import asyncio, pytest; asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy()); raise SystemExit(pytest.main(['-q']))"`.

Settings in .env are for convenience locally. Keep MIGRATION_DATABASE_URL
outside the API runtime environment in a deployed system. Never commit .env.
Migrations are forward-only; back up and rehearse restore before structural
changes. Do not rerun generation or edit an already-shared applied revision.
The real local Supabase proof is documented in `docs/security.md`; a hosted
project and managed deployment credentials are still pending.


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
The frontend includes the approved Phase 4 workspace with authenticated development-only fixtures; catalogue and tracking business APIs remain unavailable.

## MyAnimeList offline proof (Phase 3.3.1)

Permission is PENDING. Normal API startup never constructs a MyAnimeList network
client. `METADATA_PROVIDER=myanimelist` with live flags disabled resolves to the
disabled provider. Existing explicitly selected Wikidata and fixture modes continue
to work. In tests, the registry accepts an explicitly injected `httpx.MockTransport`
with APP_ENV=test and DEV_FIXTURE_MODE=true; optional mocked Wikidata demonstrates
fallback. No real Client ID is needed.

| Backend variable | Default | Effect |
|---|---|---|
| `MAL_CLIENT_ID` | empty | Secret Client ID, server-side read header only; use a fictional value in tests |
| `MAL_API_ENABLED` | `false` | `true` fails startup while permission is PENDING |
| `MAL_API_BASE_URL` | `https://api.myanimelist.net/v2` | Exact fixed HTTPS origin and version; other values fail validation |
| `MAL_REQUEST_TIMEOUT_SECONDS` | `8` | Per-attempt timeout, greater than zero and at most 15 seconds |

Keep these settings in backend `.env` or the backend process environment. Run
`uv run python -m pytest -q tests/test_myanimelist.py` for the offline proof.
Never put the identifier in `frontend/.env.local`, request query strings or logs.

### Development API contract

The existing `/v1/dev/metadata/provider`, `/search` and
`/titles/{provider}/{media_type}/{source_id}` routes accept the normalized
MyAnimeList identity in the mock-backed tests (`myanimelist/anime/42` or
`myanimelist/manga/42`). Search keeps the existing `q`, `media_type`, `limit`
(1–10) and `offset` (0–40) bounds. With no media type, the adapter allocates
alternating result slots to anime and manga; sparse pages can continue. Only a
positive numeric MAL ID is accepted for detail. Reading records explicitly
classified as non-manga formats are excluded. Known counts are reported separately
from final totals, which require completed status. Unknown data remains nullable.
New optional normalized fields include synopsis, partial ISO start/end dates,
genres, studios/authors, source popularity/rank and reported reading counts.

The synthetic adapter declares search/detail only. Units, relations and release
lists return 501; invalid identities 422; missing titles 404; rate limits 429
with Retry-After; other upstream failures 503. Responses use `Cache-Control:
no-store`. The fallback proof switches search providers on unavailable/throttled
or unsupported media searches, preserving source identities and never combining
conflicting records. Detail queries dispatch by exact source identity. A switched
search may have different paging coverage; restart at offset zero for fresh results.
No covers, cached MAL responses, account sync, writes or persistent catalogue
ingestion are enabled. Public `/v1/capabilities` still reports catalogue and
tracking as unavailable. The frontend continues to call the FastAPI backend for
foundation status and has no MAL credentials or direct provider calls.

## Phase 3.6 validation and handoff

See [environment setup](../docs/environment-setup.md), [verification](../docs/verification-report.md), [final report](../docs/phase3-report.md) and [handoff](../docs/phase4-handoff.md). Runtime pins are Python 3.12.16 / uv 0.13.16 and Node 24.14.0 / pnpm 11.25.0. Contract version 1.0.1. Local Auth proof passed; hosted deployment and Phase 4 require owner approval.

Phase 4 did not modify backend domain services or migrations. See [Phase 4 local preview](../docs/phase4-local-preview.md) for running the existing isolated Auth stack with the revised frontend.

## Phase 5 core API

Upgrade using the migration role with uv run alembic upgrade head. The new 0005_core_release migration is additive. Core catalogue, library, profile, session, progress, dashboard and activity endpoints use verified owner-scoped transactions. The API contract version is 1.1.0. See [release scope and setup](../docs/phase5-report.md).

## Kitsu synthetic provider proof

KITSU_API_ENABLED=false is enforced until provider permission is verified.
The adapter uses the configured fixed HTTPS base and a mock HTTP transport only.
Run pytest tests/test_kitsu.py for normalization and failure tests.
See [Phase 5.2.1 report](../docs/phase5.2.1-kitsu-report.md) for the isolated UI proof.

## Phase 5 acceptance audit

Backend 0.2.2 exports contract 1.3.0. The existing migration 0005 remains the schema head. New PostgreSQL regressions exercise catalogue/library persistence, concurrent revision checks, progress corrections and rollback. See the [completion report](../docs/phase5-completion-report.md).

## Phase 6A API

Upgrade the configured migration database using `uv run alembic upgrade head` after taking a backup. The Phase 6A migration is additive. Contract 1.4.0 exposes private unit management, range preview, expanded progress commands and activity filters. See the [Phase 6A report](../docs/phase6a-report.md).

## Phase 6B organization API

Back up the configured database then run `uv run alembic upgrade head` with its migration role. Revision 0007 adds owner-scoped organizational tables, release schedules and nullable title content ratings. Contract 1.5.0 documents the API. Live metadata refresh remains disabled. See the [Phase 6B report](../docs/phase6b-report.md).
