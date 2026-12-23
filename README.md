# AniChronicles

A private anime, manga, manhwa and manhua tracking application. This repository
contains the **Phase 3 engineering foundation and Phase 4 core frontend** and a local-only metadata
provider proof. MyAnimeList permission is PENDING and its adapter runs only with
synthetic HTTP responses in tests. Phase 3.4 adds verified Supabase authentication,
private profile bootstrap and a protected account page with an explicit local
setup. The approved Phase 4 interface uses authenticated development-only fixtures. Real catalogue and tracking business services remain future work. Authentication and metadata providers are disabled by default.

## Layout

- `frontend/` — independent Next.js / TypeScript / Tailwind workspace.
- `backend/` — independent FastAPI / SQLAlchemy / PostgreSQL / Alembic workspace.
- `docs/` — architecture and current implementation status.
- `.github/workflows/` — independent frontend and backend CI workflows.

The original architecture proposed two Git repositories; the owner supplied this
single repository, so we maintain two separately installable workspaces here.
See [the architecture notes](docs/architecture.md) and
[implementation status](docs/implementation-status.md).

The [metadata provider decision register](docs/providers/decision-register.md)
records the current rights and verification evidence. Keep `MAL_API_ENABLED=false`.
No MyAnimeList credential is required to install or test this repository.

For authentication setup, the reproducible real local Supabase Auth proof, and
the remaining hosted deployment gates, see [authentication and threat model](docs/security.md).

Phase 3.5 publishes the versioned foundation OpenAPI contract, pins the frontend
snapshot and generated TypeScript, and defines draft business schemas without
enabling unfinished routes. See [API contract and Phase 4 handoff](docs/api-contracts.md).

## Local setup (Windows PowerShell, macOS or Linux)

Prerequisites: Git, Docker Desktop (or an equivalent local PostgreSQL 16 setup),
Python 3.12.16, uv 0.13.16, Node 24.14.0, pnpm 11.25.0. These are development tools,
not cloud services. The lockfiles record dependencies.

```sh
git clone https://github.com/Archit1906/AniChronicle.git
cd AniChronicle
cd backend
uv sync --locked
docker compose up -d --wait
```

Copy `backend/.env.example` to `backend/.env` (PowerShell:
`Copy-Item .env.example .env`; bash: `cp .env.example .env`).
The example passwords are **local-only**. The compose service binds only to
127.0.0.1. Do not expose it to an external network or use these credentials for
a hosted database. PostgreSQL initialization runs the bootstrap SQL once on a
new volume. Do not delete your DB volume to fix an upgrade.

```sh
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

For a proper runtime environment, put only `DATABASE_URL` and `APP_ENV=local`
in the API process environment; keep migration credentials in a separate
migration environment. The API config does not consume migration credentials.

In a second terminal, from the cloned repo:

```sh
cd frontend
pnpm install --frozen-lockfile
```

Copy `frontend/.env.example` to `frontend/.env.local`, then:

```sh
pnpm dev
```

Open http://localhost:3000. The foundation status page shows the actual backend
and database readiness, including unavailable states. Backend endpoints:
http://localhost:8000/health/live, /health/ready, /v1/version, /v1/capabilities.
Optional local API docs: http://localhost:8000/docs. Once Auth is configured,
`/login` and `/account` provide the minimal sign-in and account foundation;
FastAPI exposes `GET /v1/me` and `POST /v1/me/bootstrap` through the same-origin
Next.js gateway.

For testing, create a disposable local DB as documented in backend/README.md.
Never seed a real account/database. See [frontend instructions](frontend/README.md)
and [backend instructions](backend/README.md). No Supabase account required yet.

## Phase 3.6 verification and handoff

**CONDITIONALLY READY**. The local foundation passed real PostgreSQL, backup/restore, two-user Auth and gateway proofs. Owner approval of high-fidelity UI and Phase 4 remains outstanding. Preview/production remain gated.

- [Final implementation report](docs/phase3-report.md)
- [Environment setup](docs/environment-setup.md)
- [Database ERD, migrations and backup](docs/database-and-backup.md)
- [Verification report](docs/verification-report.md)
- [Free-tier deployment readiness](docs/deployment-readiness.md)
- [77-requirement traceability matrix](docs/requirements-traceability.md)
- [Risk register](docs/risk-register.md)
- [Phase 4 handoff](docs/phase4-handoff.md)

## Phase 4 core frontend

The owner approved the representative visual mockups and the existing independent workspace arrangement. Real local Auth and profile APIs remain connected. Dashboard, Discover, Anime/Reading libraries, title detail, progress editing and Settings are available through the explicit local development fixture preview.

- [Run the Phase 4 local preview](docs/phase4-local-preview.md)
- [Design approval](docs/phase4-review.md)
- [Shared components](docs/phase4-components.md)
- [Phase 4 implementation report](docs/phase4-report.md)

MAL remains PENDING and disabled. Hosted deployment is still gated. Phase 5 business API implementation is outside this release.

## Phase 5 — Manual tracking preview

After starting PostgreSQL, apply the new migration from the backend workspace using the migration database URL: **uv run alembic upgrade head**. Keep an existing database backup before upgrading. Run the backend and frontend using the existing local Auth setup. Sign in, select Discover → Add manually, create a title and log a unit. The library and progress will persist after reload and sign-in in another browser to the same local backend.

Read [Phase 5 report](docs/phase5-report.md) and [tracking engine](docs/tracking-engine.md). Automatic discovery and hosted deployment remain gated.

## Phase 5.2.1 — Kitsu

Kitsu is the preferred automatic catalogue candidate. The backend configuration defaults
to KITSU_API_ENABLED=false and METADATA_PROVIDER=none. Kitsu authentication is unnecessary
for the documented public read endpoints, and no API key is required for the offline
adapter tests. Terms could not be verified, so live discovery and import are disabled.
The existing manual tracker is available. See [Kitsu report](docs/phase5.2.1-kitsu-report.md).

## Phase 5 acceptance audit

The manual release uses API contract 1.3.0. Read the [Phase 5 completion report](docs/phase5-completion-report.md) for verified workflows and release gates. Existing databases at migration 0005 require no new migration.

## Phase 6A advanced tracking

Advanced tracking extends the manual release with unit checklists, explicit private unit and edition management, historical sessions, batch operations, date corrections and an authenticated filtered timeline. Backend 0.3.0 and contract 1.4.0 require migration `0006_advanced_tracking`. See the [Phase 6A report](docs/phase6a-report.md) and [tracking engine](docs/tracking-engine.md).

## Phase 6B library organization

Persistent favorites, private collections/tags, atomic library batches, manual franchise relationships, manual calendar entries and spoiler/content visibility are available in the local manual release. Backend 0.4.0 and API contract 1.5.0 require additive migration `0007_library_organization`. See the [Phase 6B report](docs/phase6b-report.md).
