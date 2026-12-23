# Frontend workspace

Node 24 and pnpm 11.25.0; use the committed lockfile. Copy .env.example to
.env.local and run `pnpm install --frozen-lockfile`, then `pnpm dev`. Set
BACKEND_API_BASE_URL to the fixed local FastAPI origin. No client-side domain
token or metadata provider key exists. The status route and local authentication
foundation are implemented.
The web server fetches live backend version/readiness with timeout and no
cache; no fake catalogue or login is shown. The approved Midnight Violet design system and core Phase 4 pages are implemented.

Set the Auth values in `.env.local`, or use the isolated proof setup in
[docs/security.md](../docs/security.md). `/login` provides password registration
and login, `/auth/callback` handles the PKCE code, `/account` verifies identity
server-side and calls the same-origin profile gateway. Auth sessions use the
official Supabase SSR package with server-only cookie handling. Sign-out clears
the local session and navigates away from the private page. No user account or
provider credentials are required for the default foundation build.

Checks: `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`.

Phase 3.5 uses pinned backend snapshots in `contracts/` and generated
TypeScript in `lib/contracts/`. Run `pnpm contract:generate` after a reviewed
backend contract export and `pnpm contract:check` to verify digest and generated
outputs. The account page uses the same-origin typed client in `lib/api-client.ts`.
The Phase 4 UI uses the explicit dev/test fixture service with
`APP_ENV=local` and `DEV_FIXTURE_MODE=true`; real API failures remain errors.
See [integration and fixture documentation](../docs/api-contracts.md).

## Phase 3.6 validation and handoff

See [environment setup](../docs/environment-setup.md), [verification](../docs/verification-report.md), [final report](../docs/phase3-report.md) and [handoff](../docs/phase4-handoff.md). Runtime pins are Python 3.12.16 / uv 0.13.16 and Node 24.14.0 / pnpm 11.25.0. Contract version 1.0.1. Local Auth proof passed; hosted deployment and Phase 4 require owner approval.

## Phase 4 authenticated frontend preview

Follow [Phase 4 local preview](../docs/phase4-local-preview.md) to start the isolated real Supabase Auth proof and Next.js in development mode. The protected Dashboard, Discover, Anime and Reading libraries, detail, settings and supporting preview screens use typed, fictional in-memory data only when `APP_ENV=local` and `DEV_FIXTURE_MODE=true`. Actual auth and profile calls remain the implemented foundation endpoints. Production builds reject fixtures. See [component inventory](../docs/phase4-components.md) and [implementation report](../docs/phase4-report.md).

The browser smoke command is `node scripts/probe-phase4.mjs` after the explicitly opted-in local setup. It uses installed Edge by default and captures actual screenshots.

## Phase 5 connected workspace

With local Auth and backend configured, sign in and open the dashboard. The workspace now uses the real API for manual title creation, tracking, library and profile preferences. Use DEV_FIXTURE_MODE=false. Run pnpm contract:check and pnpm build to verify the pinned contract and bundle. The local real Auth browser proof is scripts/probe-phase5.mjs and requires ANI_RUN_AUTH_PROOF=true and APP_ENV=local with the disposable proof services. See [Phase 5 report](../docs/phase5-report.md).

## Gated catalogue candidates

Contract v1.2.0 adds candidate search/details to the existing Discover page.
The frontend reads capability flags server-side and only requests external candidates
when the backend enables automatic discovery. Candidate import has a separate flag.
The normal release keeps both false. Existing manual titles and tracking remain functional.

## Phase 5 acceptance audit

The workspace pins contract 1.3.0, with per-unit undo eligibility and completed session counts. For the local authenticated acceptance proof, use the disposable Auth/API stack and run the opt-in script described above. The [completion report](../docs/phase5-completion-report.md) documents its scope.

## Phase 6A tracking and activity

The title Progress tab provides a paginated checklist with private units, session selection, independent volume progress, batch controls, and historical dates/notes. The History tab and Activity page use real authenticated timeline queries. Run the opt-in `scripts/probe-phase6a.mjs` against the disposable Auth/API proof stack with fixture mode disabled. See the [Phase 6A report](../docs/phase6a-report.md).

## Phase 6B organization and calendar

Collections and Favorites include search/sort/view controls, private tags and explicit group membership. Anime/reading libraries have reviewed atomic multi-selection actions. Franchise and calendar pages use authenticated real API data. The calendar supports the month grid and weekly agenda with manual date certainty/rescheduling; settings govern spoiler/content visibility. The opt-in `scripts/probe-phase6b.mjs` uses the disposable local Auth stack. See the [report](../docs/phase6b-report.md).
