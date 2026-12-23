# Phase 3.6 verification — 21 December 2026

Fresh GitHub clone of branch phase-3.5-contracts at 59573ca82cfd4d72e2ab69b00c646cbe4ca16cc4; working tree initially clean. All databases and Auth accounts used below are disposable and synthetic. Original owner's DB and working records were untouched.

| Command / check | Exit | Evidence |
|---|---:|---|
| git clone --branch phase-3.5-contracts (GitHub) | 0 | Clean checkout at stated SHA |
| uv sync --locked --group dev; uv pip check | 0 | Python 3.12.16, uv 0.13.16, 44 packages |
| uv audit --locked | 0 | Zero vulnerabilities and adverse statuses |
| pnpm install --frozen-lockfile | 0 | Node 24.14.0, pnpm 11.25.0, approximately 390 packages |
| pnpm audit (initial) | 1 | Two High/two Moderate PostCSS advisories (GHSA-6g55-p6wh-862q, GHSA-r28c-9q8g-f849, GHSA-fxqj-rqcc-2cmp, GHSA-qx2v-qp2m-jg93) |
| pnpm audit (patched override to 8.5.35) | 0 | All severity counts zero |
| ruff check / ruff format --check / mypy app scripts | 0 | Clean final source (34 typed modules); initial new audit script lint/type issues corrected |
| alembic upgrade 0002_catalogue; upgrade head; alembic current; alembic check | 0 | PostgreSQL 16, head 0004_policies; zero drift |
| alembic check (Auth-linked database) | 0 | Initially detected external Auth FK removal; exact exclusion fixed |
| python scripts/seed_dev.py | 0 | Synthetic fixtures installed |
| pytest -q (fresh DB, Windows selector loop) | 0 | **104 passed, 0 failed, 0 skipped**, 1 Starlette/httpx deprecation warning |
| pg_dump / pg_restore / python -m scripts.audit_database | 0 | 12 tables, 69 constraint identities, 34 indexes; row digests matched. Check-expression casts differed after dump replay; exact FK/unique definitions and policy/grant structure matched. |
| alembic check; pytest -q (restored DB) | 0 | No drift; **104 passed, 0 failed, 0 skipped** |
| python -m scripts.export_contract --pin-frontend ../frontend/contracts; python -m scripts.export_contract --check --pin-frontend ../frontend/contracts | 0 | Reproducible foundation/draft artifacts and pinned checksums |
| pnpm contract:generate; pnpm contract:check | 0 | Generated types and fixtures matched |
| pnpm lint; pnpm typecheck; pnpm test; pnpm build | 0 | **16 passed, 0 failed, 0 skipped**, Next production build; Node module-type warnings |
| python -m scripts.probe_auth | 0 | Real two-user local Auth + profile, refresh, login/logout, isolation and restricted SQL |
| node scripts/probe-contract.mjs | 0 | Actual typed gateway client registration, bootstrap, correlation, read and logout |
| HTTP /health/live, /health/ready, /v1/version, /v1/capabilities, login?status=constructor | 0 | Live/ready; API v1, 0.1.0, contract 1.0.1; authentication true, other capabilities false; login HTTP 200 |
| Secret scanner initial tracked/history | 0 | 109 tracked, 160 historical blobs, zero potential findings (heuristic) |

Actual redacted integration output:
```text
Two real registrations, protected pages and idempotent profile bootstrap: PASS
Gateway CSRF, route allowlist, unsafe redirect and ownership input: PASS
Real SSR session refresh: PASS
Real password login, local logout, independent sessions: PASS
Real Auth user foreign keys, shared catalogue, private reads/writes, role denial and pool isolation: PASS
Real generated-type API client: registration, typed bootstrap, correlation, reads and logout PASS
/health/live {"status":"live"}
/health/ready {"status":"ready"}
/v1/version {"version":"0.1.0","api":"v1","contract_version":"1.0.1"}
```

## Reproduction

Use [environment setup](environment-setup.md) and [database recovery](database-and-backup.md). Within backend, for fresh database tests set APP_ENV=test, DEV_FIXTURE_MODE=true, MIGRATION_DATABASE_URL to the ani_migrator local URL on port 55436, TEST_DATABASE_URL to ani_app, and TEST_ADMIN_DATABASE_URL to the local postgres test URL. All use database anichronicles; for restore repeat with anichronicles_restore. Credentials are the example local-only passwords documented in .env.example. Windows requires the psycopg-compatible selector policy:

```powershell
uv run ruff check app migrations scripts tests
uv run ruff format --check app migrations scripts tests
uv run mypy app scripts
uv run python -c 'import asyncio,pytest;asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy()); raise SystemExit(pytest.main(["-q"]))'
uv run python -m scripts.audit_secrets --history
uv run python -m scripts.export_contract --check --pin-frontend ../frontend/contracts
```

Linux CI uses `uv run python -m pytest -q --strict-markers`. Docker Auth proof uses the steps in [security](security.md) (local Auth 54321, DB 55435, FastAPI 8304, frontend 3304). Run the production-built Next app with local environment, actual generated publishable Auth key and API origin, and `ANI_RUN_AUTH_PROOF=true` exclusively in the proof process. Run backend `uv run python -m scripts.probe_auth` and frontend `node scripts/probe-contract.mjs`. No real secrets or user identifiers are included in this report.

Frontend:
```powershell
pnpm audit
pnpm contract:generate
pnpm contract:check
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

No live MAL connection, no repeat external Wikidata network call (prior bounded local live proof + this phase provider tests), no hosted preview deployment, no owner-approved high-fidelity UI mockups. Local proof test results are distinct from those outstanding gates.

## Final pre-publication scan

At audited revision 3b3bacdd826e7f6094ce2116db1e9bc444b5ea59, the heuristic scanner inspected 128 tracked files and 213 historical blobs, reporting zero potential findings (exit 0). The frontend lockfile was reinstalled with the explicit PostCSS 8.5.35 manifest pin and the final pnpm audit reported no known vulnerabilities (exit 0).

## Published GitHub Actions verification

- Backend foundation [run 50798219083](https://github.com/Archit1906/AniChronicle/actions/runs/50798219083), commit 089b30662ce4338873908d102d81ccb7e76d840f: success. All workflow steps passed, including `uv audit`, redacted secret scan, Ruff, mypy, contract pin, migrations, `alembic check` and 104 tests (0 failed, 0 skipped, 1 warning).
- Frontend foundation [run 50798227938](https://github.com/Archit1906/AniChronicle/actions/runs/50798227938), commit 3b3bacdd826e7f6094ce2116db1e9bc444b5ea59: success. All workflow steps passed, including frozen lock install, audit (no known vulnerabilities), contract check, lint, typing, 16 tests (0 failed, 0 skipped) and production build.
- The API contract tag `api-contract-v1.0.1` resolves to 671482c739128d49b55b35dd6308d891a1172f89. Later documentation-only commits record final CI evidence. Every changed file was committed and pushed individually on `phase-3.6-readiness`.

## Phase 5 verification

105 backend tests passed against the isolated PostgreSQL database, 19 frontend tests passed, zero failed or skipped. Ruff, mypy, ESLint, TypeScript, generated contract checks, production build and both unauthenticated/authenticated production browser smoke passed. Real browser proof created private manual anime and reading titles, logged episode and fractional chapter progress, saved profile preferences and verified persistence and isolation. See [Phase 5 report and screenshots](phase5-report.md).

## Phase 5.2.1 verification

- 31 new Kitsu adapter and candidate API tests, 136 total backend tests passed on real
  isolated PostgreSQL (zero failures/skips). PostgreSQL migration and Alembic model
  check passed. The existing owner-scoped tracking tests now explicitly assert that
  Kitsu candidate imports are denied without creating library rows.
- 22 frontend tests passed (zero failures/skips), ESLint, TypeScript, Ruff, mypy and
  backend/frontend pinned contract checks passed. The production build passed.
- Real authenticated production browser smoke passed. The isolated synthetic Kitsu UI
  proof verified candidate search, details, source attribution, separate community score,
  disabled import, provider outage, and persistent manual episode logs. It observed
  zero browser requests to Kitsu or its image hosts.
- Ordinary runtime capabilities explicitly report automatic_discovery, candidate_import,
  kitsu and myanimelist false. Live Kitsu coverage was not exercised because permission
  remains pending.

See [Phase 5.2.1 report](phase5.2.1-kitsu-report.md).

## Phase 5 core acceptance audit

Isolated PostgreSQL migrated and seeded successfully. Alembic model check, all 141 backend tests (including five new real PostgreSQL acceptance tests), Ruff, mypy, ESLint, TypeScript, 22 frontend tests, generated contracts and production build passed. The existing local Auth proof and detailed acceptance results are recorded in the [Phase 5 completion report](phase5-completion-report.md). Provider adapter tests remain synthetic.

## Phase 6A verification

Phase 5 baseline: 141 backend tests and 22 frontend tests. The additive migration was tested from seeded schema 0005 and on a clean Auth-linked database; Alembic model check passed. Final backend suite: 145 passed, including four new real PostgreSQL acceptance tests. Frontend: 23 passed, including a new gateway guard test. Ruff, mypy, ESLint, TypeScript, contract generation/check and Next production build passed. The existing full authenticated Phase 5 browser acceptance passed on the Phase 6A build. Phase 6A real Auth production browser proof passed, including a 390px mobile checklist, historic date correction, private units, ranges and session history. See the [Phase 6A report](phase6a-report.md) for screenshots and detailed evidence.

## Phase 6B regression evidence

Phase 6A baseline: 145 backend and 23 frontend tests. Final integration suite: 150 passed, including five new real PostgreSQL tests for favorites, collections/tags, bulk conflicts, relationship isolation/correction, calendar date precision and metadata refresh preservation. Frontend: 25 passed, including bounded Phase 6B gateway and content visibility tests. Ruff, format, mypy, ESLint, TypeScript, API contract checks, Alembic and production build passed. Phase 6A and Phase 5 real Auth browser regressions passed. Full Phase 6B authenticated browser acceptance passed, including mixed collections, tags, batch actions, a private franchise, manual rescheduling, spoiler visibility, mobile display, sign-in persistence and account denial. See the [Phase 6B report](phase6b-report.md).
