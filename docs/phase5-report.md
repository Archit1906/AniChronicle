# Phase 5 — Core backend and first usable manual-tracking preview

## Release scope

Owner-authorized Phase 5 connects the Phase 4 workspace to the authenticated API, with durable PostgreSQL storage. The repository remains a single Git repository with independent frontend and backend workspaces. Automatic discovery, MAL ingestion, public deployment and Phase 6 features remain pending provider and owner authorization.

## Implemented endpoints

| Method | Endpoint | Behavior |
|---|---|---|
| GET, PATCH | /v1/me | Read and revise private account profile and supported preferences |
| POST | /v1/me/bootstrap | Idempotent authenticated profile bootstrap |
| GET | /v1/catalog/search | Local owner-visible catalogue search with filters and paging |
| GET | /v1/catalog/titles/{title_id} | Canonical title details and available provenance |
| POST | /v1/catalog/manual | Private title and optional atomic library add |
| PATCH | /v1/catalog/manual/{title_id} | Owner-only metadata correction |
| GET | /v1/catalog/titles/{title_id}/units | Ordered local units |
| GET, POST | /v1/library | Filtered personal library and duplicate-safe addition |
| GET, PATCH, DELETE | /v1/library/{entry_id} | Read, update and confirmed archival |
| GET, POST | /v1/library/{entry_id}/sessions | Pass history and explicit session creation |
| GET, POST | /v1/sessions/{session_id}/progress | Paged unit state and durable progress commands |
| POST | /v1/sessions/{session_id}/complete | Explicit session completion |
| GET | /v1/dashboard | Database-backed status counts and continue items |
| GET | /v1/activity | Timestamp-aware, paginated activity events |

Contract v1.1.0 is exported deterministically from actual FastAPI routes. The frontend pins the generated artifacts and uses a same-origin authenticated gateway. Draft endpoints remain outside the allowlist.

## Database and tracking

Migration 0005_core_release adds nullable library archive time and private manual genres. Previous migrations are preserved. The application role uses transaction-local verified UUID scope, forced RLS and compound owner references. The owner profile lock coordinates mutation revisions and receipts. Events, unit projections, session and entry revisions, and receipt are committed in a single transaction. Replays return the stored result for the same command fingerprint. Reuse of an ID with changed contents is rejected. A stale revision yields a typed conflict.

Completed unit counts are distinct. Known totals use a bounded percentage, unknown totals have null percentages. Chapter labels are explicit strings, volume and chapter progress are independent. Range logging operates on ordered existing units, and historical dates preserve their original precision. The latest effective event can be corrected by a compensating event. A library removal archives the entry while retaining the ledger and title. Re-adding restores the entry identity.

## Frontend

The authenticated workspace now loads the API before showing the library. It provides manual title creation and editing, library status/rating/notes/dates, progress logging, session initiation, history, latest eligible undo, account preferences, and actual dashboard counts. Error and loading states use live request outcomes. Mutation dialogs wait for server acknowledgement. Network uncertainty offers retry of the same operation; revision conflicts prompt refresh and review. The historical Phase 4 fixture utilities are retained for isolated tests, without use in the connected workspace or production client bundles.

## Local verification

| Check | Result |
|---|---|
| Prior schema with synthetic records upgraded to 0005; fresh Auth-linked schema migrated; Alembic model checks | Passed |
| Backend Ruff lint and format, mypy | Passed |
| Backend regression with real PostgreSQL, 105 passed, zero failed/skipped | Passed |
| Frontend ESLint, TypeScript, 19 tests passed, generated contract verification | Passed |
| Production build and unauthenticated browser smoke | Passed |
| Authenticated production build with fixture mode disabled | Passed |
| Real local Auth, manual anime and fractional chapter progress, profile update, reload, independent browser persistence, foreign-account denial | Passed |
| User's existing database | Untouched; migration verified on isolated databases |

The new PostgreSQL regression covers duplicate operation replay, concurrent duplicate retry, stale revision, nonsequential consumption and resume point, correcting without destroying history, private rating/notes, owner boundaries and confirmed library archive. It also exercises unknown-total fractional chapter logging, independent volumes, out-of-range rejection, explicit completion and repeat sessions.

No signed Auth token or credential is included in screenshots. All pictured title and account data are synthetic.

- [Empty real account](phase5-screenshots/empty-dashboard.png)
- [Persisted anime progress](phase5-screenshots/persisted-anime.png)
- [Dashboard](phase5-screenshots/dashboard.png)
- [Fractional chapter tracking](phase5-screenshots/fractional-reading.png)
- [Independent mobile browser](phase5-screenshots/mobile-persisted.png)

## Release limitations and remaining work

- Manual tracking is the available release. External discovery, provider artwork, schedule data and provider refresh await approved capabilities.
- Auth is local proof only. Hosted configuration and owner-approved deployment remain prerequisites.
- The client loads page-bounded results for the personal workspace. Larger-library optimization, offline synchronization and durable queues remain later-phase work.
- Advanced analytics, calendar, recommendations, collections, export, notifications, account deletion and full reread/rewatch management remain future phases.
- Profile title language and spoiler preferences persist; catalogue translation and comprehensive spoiler filtering depend on future services.
- Historical Phase 4 fixture browser probe is superseded by the Phase 5 real-auth probe. The new test is opt-in and uses local disposable accounts.
- The new commit is identified by branch phase-5-core-backend and contract tag api-contract-v1.1.0. The immutable commit hash is available in Git history.

Phase 6 requires owner review of this preview and separate authorization. No hosted deployment was performed.
