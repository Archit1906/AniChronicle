# Implementation status — Phase 3.1 / 3.2

## Delivered
- [x] One Git repository with separate independent frontend/backend workspaces
- [x] Reproducible pnpm and uv lockfiles, typed Next.js and FastAPI scaffold
- [x] Local PostgreSQL compose setup, environment examples, README, AGENTS.md
- [x] Independent CI definitions for lint, typing, tests, migration and frontend build
- [x] Actual frontend connection to backend health/version, honest readiness states
- [x] Twelve core PostgreSQL tables / SQLAlchemy mappings, four frozen migrations
- [x] Compound owner FKs, unique library/open-session/operation identities, exact ratings,
  null/date precision, stable chapter/volume identity, forced RLS and immutable scopes
- [x] Separate migration/runtime roles, transaction-local account identity, event append-only runtime grants
- [x] Guarded synthetic local fixture script including two fake accounts, four media types,
  unknown totals, fractional chapter, volume and prior session
- [x] Real PostgreSQL integration tests and local build/smoke checks

## Verified locally (21 Dec 2026)
- Python 3.12.16, uv 0.13.15; Node 24.24.0, pnpm 11.25.0, Next 16.5.3.
- Backend locked dependency installation; Ruff lint and formatting, mypy: PASS.
- PostgreSQL 16.16: initialized real disposable DB and upgraded 0002 → head;
  new second disposable DB independently upgraded from empty → head: PASS.
- Synthetic seed and 13 backend tests (5 foundation + 8 real PostgreSQL): PASS, zero skipped;
  repeated against fresh migrated DB. Negative tests exercise the restricted ani_app role.
- Frontend frozen lock install, ESLint, TypeScript, one foundation smoke assertion,
  Next production build: PASS.
- Live HTTP smoke: production-built Next page reported Connected, API 0.1.0,
  and Ready from actual FastAPI + restricted PostgreSQL role: PASS.
- TestClient emits a Starlette/httpx compatibility deprecation warning; no test failure.
- Docker Compose itself was not launched here; actual PostgreSQL 16 binary and
  equivalent bootstrap/migration setup were tested instead.

## Not yet implemented or validated
- Phase 3.3: live metadata provider permission/coverage validation, normalized adapter.
- Phase 3.4: Supabase Auth, auth.users-linked profile, real two-account auth verification,
  hosted role setup, protected gateway/route flows, hosted deployment.
- Phase 3.5: published/pinned OpenAPI business contract and generated frontend types.
- Phase 3.6: full handoff, cloud/backup/restore and final acceptance.
- Core progress service, idempotent replay, sync conflicts, correction/undo,
  CRUD and analytics endpoints remain later work; DB constraints are not those services.
- UI design pages and advanced data tables remain later phases.
- No paid or cloud services, real credentials, real account records or live providers used.
- CI definitions are committed; local checks above are evidence, not a claim that
  GitHub-hosted CI has already run.

## Next action
Phase 3.3 provider evaluation with manual/fixture fallback and deny-by-default live
provider. Continue to 3.4 only using genuine Auth verification. Do not enable
preview/production while auth is pending.
