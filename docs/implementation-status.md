# Implementation status — Phase 3 / 4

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

## Phase 3.5 API contracts and frontend integration (21 Dec 2026)

- [x] Six actual foundation endpoints with typed Pydantic request/response
  contracts, bearer scheme, standardized safe error envelopes, request IDs,
  UTC timestamps, major API version and explicit disabled capability flags.
- [x] Reusable cursor pagination (20 default, 100 maximum), revision and
  operation identity contracts. Local-only metadata proof retains its bounds.
- [x] 62 Section 10 future method/path contracts with Pydantic-validated
  examples, detailed core Phase 5 models, explicit draft status and target
  phases. No draft handler was registered in FastAPI or the gateway.
- [x] Reproducible exported OpenAPI 3.1, separate draft document and validated
  fixture examples under `backend/contracts/`. Frontend snapshots are
  byte-identical and SHA-256 pinned. Contract version 1.0.0, backend version
  0.1.0, version reference `api-contract-v1.0.0`.
- [x] Pinned openapi-typescript 7.13.0 generated foundation/draft types plus
  typed fixtures. Reproducibility, manifest and cross-workspace pin checks
  pass; CI checks for drift.
- [x] Account page uses the typed same-origin client with bounded timeouts,
  cancellation, safe typed error mapping, correlation IDs and bootstrap only
  on the documented conflict. The gateway retains the verified subject,
  CSRF, allowlist, private no-store and response projection safeguards.
- [x] Development-only fixture service for dashboard, all media kinds,
  detail, library, progress, activity, collections and analytics, including
  empty/loading/error states, unknown totals, fictional data and local
  placeholder artwork. Preview/production fixture mode fails closed.
- [x] All 98 backend tests passed on migrated, seeded disposable PostgreSQL
  17, including signed-token, RLS, contract validation and artifact tests.
  Backend Ruff lint/format and mypy passed. All 13 frontend tests, generated
  type checking, ESLint, production build and contract checks passed.
- [x] Recreated real Supabase Auth v2.199.0 and PostgreSQL 16 proof stack.
  Existing Phase 3.4 two-account acceptance suite passed again. The new
  generated-type API client independently registered a fictional account,
  received the typed bootstrap-required response, created and re-read the
  profile through the running Next.js/FastAPI gateway, verified request ID
  propagation and proved logout. No hosted credentials or personal data used.
- [x] [Contract documentation, command reference and Phase 4 handoff](api-contracts.md).

The Phase 3.5 local acceptance criteria are verified. Draft business contracts
remain non-operational; hosting and verified email delivery remain gated.

## Not yet implemented or validated
- Hosted deployment remains pending; local Phase 3.6 recovery was later verified.
- Core progress service, idempotent replay, sync conflicts, correction/undo,
  CRUD and analytics endpoints remain later work; DB constraints are not those services.
- UI design pages and advanced data tables remain later phases.
- No paid or hosted services, real credentials or real account records used;
  live Wikidata was explicitly enabled only for the local proof.
- CI definitions are committed; new CI results must be checked for each commit.

## Next action
Phase 3.5 local contract and authenticated integration verification is complete.
Hosted preview/production remains gated; MAL permission remains PENDING.
This historical next action was superseded by the Phase 3.6 verification below.

## Phase 3.6 verification and readiness (21 Dec 2026)

- [x] Clean GitHub checkout installed, explicit Python/Node/uv/pnpm pins.
- [x] Dependency scan remediated PostCSS advisories; backend and frontend audit clear.
- [x] Real PostgreSQL migrations and Auth-linked schema checks; synthetic backup restoration and full 104-test suite on both original synthetic and restored DB (zero failed/skipped).
- [x] Actual two-account Auth and typed gateway proof; 16 frontend tests passed (zero failed/skipped), lint, typecheck, build, contract checks.
- [x] Contract 1.0.1 with bounded request errors, matching snapshots/types.
- [x] All 77 requirement IDs, security/deployment/runbook and handoff documentation.
- [ ] Owner confirmation of ADR-001, high-fidelity UI approval and Phase 4 authorization; hosted deployment gates still closed.

**CONDITIONALLY READY**. MAL stays PENDING; automatic production catalogue unavailable. See [final report](phase3-report.md) and [evidence](verification-report.md).

## Phase 4 core frontend (21 Dec 2026)

- [x] Owner confirmed the existing independent workspace arrangement and approved the representative visual mockups before implementation.
- [x] Semantic Midnight Violet tokens, locally self-hosted licensed Noto Japanese typography, Lucide icons, shared UI and responsive top navigation.
- [x] Real Auth screens, profile, sign-out, optional onboarding, authenticated dashboard and protected route shell.
- [x] Typed local fixture discovery/search, manual title entry, two libraries, grid/list, sorting, progress, rating and status preview, title detail, history and notes.
- [x] Device theme and preferences, disabled supporting functions, explicit fixture state selector.
- [x] Fixture data remains opt-in and memory-only; actual foundation contract pin unchanged. No new backend domain APIs or migrations.
- [x] 19 frontend tests, local real Auth and production smoke, seven responsive widths, 30 actual screenshots, lint/types/build/contract/audit passed. The owner explicitly approved the implemented Phase 4 frontend for handoff.
- [ ] Connected catalogue, manual creation, persistence, progress transactions, account preference mutations and hosted recovery remain upcoming work.

Read [approval](phase4-review.md), [run instructions](phase4-local-preview.md), [components](phase4-components.md) and [Phase 4 report](phase4-report.md). Phase 5 requires owner authorization.

Final CI verification on 22 December 2026: backend run 50970358483 passed all 104 tests, and frontend run 50970369138 passed all 19 tests, lock/audit/contract/lint/types/build and the new Playwright production browser smoke. Owner accepted Phase 4. Phase 4 is complete; Phase 5 is awaiting separate authorization.

## Phase 5 manual-tracking preview

The authenticated core API and connected frontend are implemented and locally verified. Contract v1.1.0 and migration 0005_core_release supersede the Phase 4 fixture-only runtime. Real local Auth, persistent episode/chapter tracking across independent browser contexts, account preferences and cross-account denial were verified. Backend: 105 passed. Frontend: 19 passed. Lint, type checks, contract checks, production build, and browser smoke passed.

See [Phase 5 report](phase5-report.md), [tracking engine](tracking-engine.md), and [environment setup](environment-setup.md). External discovery and hosted deployment remain gated. Await owner review before Phase 6.

## Phase 5.2.1 — Kitsu preferred provider candidate

- [x] Official technical documentation and subtype schemas reviewed.
- [x] Mock-only adapter, bounded asynchronous transport, normalized identities, episode details,
  classifications, source ratings, categories, artwork references and related media.
- [x] Authenticated candidate discovery and detail contracts, generated TypeScript, existing
  Discover layout and details dialog, typed import command with explicit permission gate.
- [x] Fallback to synthetic Wikidata on unavailable Kitsu. Manual catalogue and tracking remain independent.
- [x] 136 backend tests and 22 frontend tests passed. Isolated browser tested synthetic candidate
  search/details and provider outage while persisting manual progress. Ordinary production build
  and authenticated smoke also passed.
- [ ] Kitsu terms, data and artwork rights, bounded live smoke and actual provider import approval.

The offline implementation is delivered. Live Kitsu remains PENDING and disabled. See
[Phase 5.2.1 report](phase5.2.1-kitsu-report.md) and the [provider decision register](providers/decision-register.md).

## Phase 5 completion audit

The core manual-tracking acceptance audit adds five PostgreSQL regressions and corrects session lifecycle, unit identity, known-total mismatch, history/undo, dashboard session counts, repeatable requests, profile settings and revision reconciliation. Backend 0.2.2, contract 1.3.0 and schema 0005. Backend 141 tests and frontend 22 tests passed, with lint, type checks, contract checks and production build. The full local real-auth production browser proof passed, including lost-response retry, tracking and correction, stale revision review, sign-in persistence, independent browser progress and account isolation. See the [Phase 5 completion report](phase5-completion-report.md) for detailed acceptance and outstanding items. Kitsu and MAL remain disabled; Phase 6 has not started.

## Phase 6A advanced tracking

- [x] Phase 5 baseline verified before changes.
- [x] Private unit and edition descriptors, identity-preserving corrections and explicit order.
- [x] Additive tracking migration, private notes and prior-completion linkage.
- [x] Real checklist, independent volume and historical session views, batch preview/commit, date correction, operation reversal and filtered timeline.
- [x] Versioned API contract 1.4.0 and gateway bounds. Live Kitsu and MAL remain disabled.
- [x] 145 backend tests, 23 frontend tests, lint, typing, contracts and production build passed locally. Real Auth Phase 6A and Phase 5 browser acceptance passed.

See [Phase 6A report](phase6a-report.md) for acceptance evidence, screenshots and known limitations. Phase 6B remains gated on owner authorization.

## Phase 6B library organization, franchises and release tracking

- [x] Verified Phase 6A baseline.
- [x] Persistent favorite controls, mixed private collections, tags, filters and atomic reviewed library batches.
- [x] Private manual franchise groups, relationship corrections, per-title progress and distinct known/unknown totals.
- [x] Manual monthly/weekly release calendar with certainty, time-zone handling, reschedule and cancellation.
- [x] Additive schema 0007, owner constraints/RLS, operation replay and revision guards.
- [x] Spoiler and content visibility preferences, metadata availability/refresh gate.
- [x] 150 backend and 25 frontend tests, lint/format/types/contracts, Alembic model check and production build passed. Phase 5, 6A and complete new 6B authenticated browser proofs passed.

Read the [Phase 6B report](phase6b-report.md) for verification, screenshots and scope limitations. Kitsu/MAL remain disabled; Phase 6C requires owner authorization.
