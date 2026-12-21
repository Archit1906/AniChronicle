# Implementation status — Phase 3.1 / 3.2 / 3.3 / 3.3.1 / 3.4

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

## Phase 3.3 delivered (21 Dec 2026)
- [x] [Provider decision and coverage register](providers/decision-register.md),
  normalized adapter protocol and capability model.
- [x] Disabled default, original synthetic fixtures, explicit local-only
  Wikidata opt-in, conservative classification and provenance.
- [x] Actual bounded live searches/detail retrieval for examples of all
  four media types; no final-count inference, no covers or source persistence.
- [x] Mocked error/rate-limit/cooldown, ambiguous identity, cache, pagination,
  configuration, fixture and development route tests.
- [x] Local-only proof endpoints, distinct from the future public business API.
- Local checks: locked dependency sync, Ruff lint and format, mypy and
  29 non-PostgreSQL tests pass (eight PostgreSQL tests deselected; no schema
  changes). The previous Phase 3.1/3.2 GitHub Actions frontend/backend workflows
  succeeded. Current commit CI will report separately. Live upstream rate
  handling was simulated rather than intentionally stressing the API.
- No new frontend, database migration, hosted deployment or account provisioning.

## Phase 3.3.1 offline implementation (21 Dec 2026)

- [x] Reviewed existing adapter, configuration, local FastAPI routes, identity
  rules and provider policy. Official MAL reference and developer agreement
  could not be opened; rights and endpoint verification remain PENDING.
- [x] Four backend MAL settings, default-disabled live access, validated fixed
  HTTPS base and secret Client ID. Live opt-in raises a configuration error.
- [x] Async test-only anime/manga search and detail adapter, normalized fields,
  source identity deduplication, conservative totals and null metadata.
- [x] Bounded retries, timeout, response validation, pagination, safe errors,
  credential protection and rate-limit cooldown. No MAL response cache or images.
- [x] Existing local API routes and registry used for synthetic tests, with a
  mocked Wikidata search fallback. Source-specific detail preserves identity.
- [x] 26 new synthetic tests, including route, auth failure, disabled provider,
  rate limit, timeout, fallback and duplicate identity coverage.
- Verification: Ruff lint and format, mypy, and frontend ESLint, TypeScript,
  foundation test and production build passed using the installed dependencies.
  All 63 backend tests passed with no skips against a new disposable local
  PostgreSQL 17 UTF-8 cluster, initialized and migrated to head; synthetic seed
  succeeded. The default Windows Proactor event loop caused the existing async
  PostgreSQL identity test to fail on the first full run; rerunning with Python's
  WindowsSelectorEventLoopPolicy passed all tests. The first disposable DB had
  SQL_ASCII encoding; reinitializing with UTF-8 resolved its setup failure.
  The existing Starlette/httpx deprecation warning is still present.
- No real MAL requests or credentials used. DB schema, frontend implementation,
  existing provider behavior and public capability gates retained. Live smoke,
  verified official parameters, retention and cover permissions are pending.

## Phase 3.4 authentication and threat boundary (21 Dec 2026)

- [x] Original master, architecture and UI/UX specifications reviewed, including
  the approved security and authentication requirements. MAL remains PENDING.
- [x] Trusted Supabase project and issuer configuration, explicit signing and
  audience allowlists, signed JWT verification, bounded JWKS rotation handling,
  local legacy Auth verification, reliable safe errors and verified UUID subject.
- [x] GET /v1/me and POST /v1/me/bootstrap with typed bootstrap-required error,
  preserved profile defaults, concurrency-safe upsert, restricted role check
  and verified transaction-local scope. Existing migrations 0001–0004 remain
  frozen; separate Auth-user FK provisioning was applied to a real Auth database.
- [x] Minimal Next.js login/registration/logout, PKCE callback, SSR refresh,
  protected account route, profile bootstrap UI and same-origin gateway.
- [x] Gateway route/method allowlist, fixed upstream, exact Origin and custom
  header, bounded request/response, timeout, sanitized errors and no-store.
- [x] Backend Ruff lint/format and mypy passed. All 92 backend tests passed on
  an isolated migrated and seeded PostgreSQL 17 UTF-8 database, including existing
  database tests, 29 new tests, concurrent profile bootstrap, signed negative
  tokens and raw/privileged role denial. The Windows selector event loop was used.
- [x] Frontend ESLint/type checking, all 8 tests and production build passed.
- [x] Actual Supabase Auth v2.199.0, PostgreSQL 16 and loopback gateway proof:
  real ES256 JWKS; core migrations and Auth-user FK applied; two fictional users
  registered, signed in/out, refreshed the session and bootstrapped profiles
  through a running Next.js production build and FastAPI. Verified cross-origin
  rejection, route allowlist, unsafe callback redirect, own/other subject
  isolation, shared catalogue references, cross-account writes denied, missing
  scope denied, raw API role privileges denied and pooled scope reset.
  The first Auth startup required a dedicated auth-schema search path; the proof
  configuration was corrected and the complete proof passed again after a fresh
  recreation of the stack using the final configuration. No real
  personal data or hosted project was used. See [the reproducible proof](security.md).
- [x] Documented future account deletion, revocation, recent-authentication,
  retention, rotation and administrative boundaries.

Local Phase 3.4 authentication and account-isolation acceptance is verified.
Hosted project provisioning, TLS/managed pooling, production configuration gate,
SMTP email confirmation/recovery and real hosted deployment remain pending.
The isolated local proof uses auto-confirmed fictional accounts. The Phase 3.5
contract generation work remains outside this phase.

## Not yet implemented or validated
- Phase 3.5: published/pinned OpenAPI business contract and generated frontend types.
- Phase 3.6: full handoff, cloud/backup/restore and final acceptance.
- Core progress service, idempotent replay, sync conflicts, correction/undo,
  CRUD and analytics endpoints remain later work; DB constraints are not those services.
- UI design pages and advanced data tables remain later phases.
- No paid or hosted services, real credentials or real account records used;
  live Wikidata was explicitly enabled only for the local proof.
- CI definitions are committed; new CI results must be checked for each commit.

## Next action
Phase 3.4 local verification is complete. Hosted preview/production remains
disabled pending managed deployment and email security verification. Phase 3.3.1
MAL permission remains PENDING. Phase 3.5 has not started.
