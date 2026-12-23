# Phase 3.5 — API contracts and frontend integration

The API major version is `v1` and the first published contract version is
`1.0.1`. The backend source is identified by the `api-contract-v1.0.1` Git tag.
The implementation uses the existing independent backend and frontend
workspaces within the AniChronicles engineering repository (ADR-001).

## Contract artifacts

| Artifact | Status |
|---|---|
| `backend/contracts/openapi.json` | Six implemented foundation endpoints |
| `backend/contracts/draft-openapi.json` | Draft-only Section 10 business inventory |
| `backend/contracts/fixtures.json` | Validated, fictional examples for Phase 4 |
| `backend/contracts/backend-version.json` | API major, contract version, backend revision and SHA-256 |
| `frontend/contracts/` | Byte-for-byte pins of all four backend artifacts |
| `frontend/lib/contracts/*.generated.ts` | Reproducible foundation, draft and fixture types |

The manifest records the digest of each JSON artifact. The registered FastAPI
operations are the source of the live OpenAPI schema. The local development
metadata routes retain their own runtime documentation and are excluded from the
foundation snapshot and frontend gateway. Draft contracts are exported from
Pydantic models and a separate route inventory, with `x-implementation-status:
draft` on every operation. The draft document is never registered with FastAPI.

## Global conventions

Use snake_case JSON, canonical UUIDs, UTC ISO 8601 timestamps, calendar dates
in YYYY-MM-DD format and nullable unknown information. Reading media has an
explicit reading type; anime uses episode totals, reading media uses
chapter/volume totals. Fractional chapter labels are strings and the unit key
and ordering are separate. Unknown totals never imply a percentage. Private
ownership always comes from verified identity.

Future list queries use `limit` (default 20, maximum 100) and an opaque
`cursor`. Results have `items`, `next_cursor` (null at the end), and
`has_more`. The link between cursor and more flag is validated. Existing local
provider proof retains its earlier bounded offset/limit contract. Future
retryable commands require UUID `operation_id`; revision-sensitive commands
also carry positive `expected_revision`. PATCH operations distinguish omitted
fields from explicit null. The future command service will enforce stored
resource state, authorization and stale-revision checks.

Errors retain the Phase 3.4 envelope shape:

```json
{
  "error": {
    "code": "REVISION_CONFLICT",
    "message": "The request conflicts with the current resource state.",
    "request_id": "00000000-0000-0000-0000-000000000099",
    "details": {
      "resource_type": "library_entry",
      "expected_revision": 1,
      "current_revision": 2,
      "retry_mode": "review"
    }
  }
}
```

Optional `field_errors` entries include a field path, safe code and safe
message. Validation responses omit raw inputs and unexpected field names.
The revision conflict example specifies a future contract; the actual profile
missing case uses HTTP 409 / BOOTSTRAP_REQUIRED. Authentication failures use
401, forbidden requests 403, missing routes 404, method mismatch 405,
validation failure 422, rate limiting 429 with Retry-After when available,
temporary failure 503, and unexpected failure a sanitized 500. Readiness is
a special minimal status response (200 ready / 503 not_ready).
Request IDs are accepted only if valid UUIDs and returned in X-Request-ID.

## Implemented endpoint status matrix

| Method | Backend path | Auth / response |
|---|---|---|
| GET | /health/live | Public, minimal live state |
| GET | /health/ready | Public, minimal readiness state |
| GET | /v1/version | Public, backend version, API major, contract version |
| GET | /v1/capabilities | Public, actual capability flags including MAL=false |
| GET | /v1/me | Supabase bearer, verified owner read, 409 bootstrap required |
| POST | /v1/me/bootstrap | Supabase bearer, empty command, idempotent profile creation |

The only browser gateway routes are GET /api/v1/me and POST
/api/v1/me/bootstrap. The server-rendered public health/version status retains
its existing fixed-origin, server-side connection. The local metadata proof
continues to have six separate development-only operations under
/v1/dev/metadata (provider, search, title detail, units, relations and releases).
MAL is disabled and no new metadata provider is activated.

## Draft endpoint status matrix

All operations below are planned. There are no corresponding draft service
handlers and the gateway rejects these routes. Request/response examples are
Pydantic-validated and included in the separate draft OpenAPI artifact. Core
manual entry, library, progress, preferences and dashboard contracts are
detailed first. Later-phase import/export delivery, job semantics,
recommendation and optional AI/tier-list behavior will be refined before
implementation against the original technical specification.

| Method | Proposed path | Target phase |
|---|---|---|
| GET | /v1/activity | 5 |
| DELETE | /v1/ai/consent | 6E |
| POST | /v1/ai/consent | 6E |
| GET | /v1/analytics | 6D |
| POST | /v1/catalog/manual | 5 |
| PATCH | /v1/catalog/manual/{title_id} | 5 |
| GET | /v1/catalog/search | 5 |
| POST | /v1/catalog/titles/{id}/relations | 6B |
| GET | /v1/catalog/titles/{title_id} | 5 |
| POST | /v1/catalog/titles/{title_id}/refresh | 6B |
| GET | /v1/catalog/titles/{title_id}/units | 5/6A |
| POST | /v1/catalog/titles/{title_id}/units | 6A |
| GET | /v1/collections | 6B |
| POST | /v1/collections | 6B |
| DELETE | /v1/collections/{id} | 6B |
| GET | /v1/collections/{id} | 6B |
| PATCH | /v1/collections/{id} | 6B |
| DELETE | /v1/collections/{id}/items/{entry_id} | 6B |
| POST | /v1/collections/{id}/items/{entry_id} | 6B |
| GET | /v1/dashboard | 5 |
| GET | /v1/export | 6C |
| GET | /v1/franchises/{id} | 6B |
| POST | /v1/imports/preview | 6C |
| GET | /v1/imports/{id} | 6C |
| POST | /v1/imports/{id}/commit | 6C |
| POST | /v1/imports/{id}/rollback | 6C |
| GET | /v1/insights | 6D/6E |
| GET | /v1/library | 5 |
| POST | /v1/library | 5 |
| DELETE | /v1/library/{entry_id} | 5 |
| GET | /v1/library/{entry_id} | 5 |
| PATCH | /v1/library/{entry_id} | 5 |
| GET | /v1/library/{entry_id}/sessions | 5/6A |
| POST | /v1/library/{entry_id}/sessions | 5 |
| DELETE | /v1/library/{entry_id}/tags/{tag_id} | 6B |
| POST | /v1/library/{entry_id}/tags/{tag_id} | 6B |
| PATCH | /v1/me | 5 |
| POST | /v1/me/deletion | 6C |
| GET | /v1/me/deletion-status | 6C |
| GET | /v1/notifications | 6E |
| PATCH | /v1/notifications/{id} | 6E |
| PATCH | /v1/recommendation-preferences | 6D |
| GET | /v1/recommendations | 6D |
| POST | /v1/recommendations/feedback | 6D |
| GET | /v1/releases | 6B |
| GET | /v1/reminders | 6E |
| POST | /v1/reminders | 6E |
| DELETE | /v1/reminders/{id} | 6E |
| PATCH | /v1/reminders/{id} | 6E |
| POST | /v1/sessions/{session_id}/complete | 5 |
| GET | /v1/sessions/{session_id}/progress | 5/6A |
| POST | /v1/sessions/{session_id}/progress | 5/6A |
| POST | /v1/sessions/{session_id}/progress/preview | 6A |
| POST | /v1/sessions/{session_id}/resume | 6A |
| POST | /v1/sync | 6C |
| GET | /v1/sync/changes | 6C |
| GET | /v1/tags | 6B |
| POST | /v1/tags | 6B |
| DELETE | /v1/tags/{id} | 6B |
| PATCH | /v1/tags/{id} | 6B |
| GET | /v1/tier-lists | 6E |
| POST | /v1/tier-lists | 6E |

## Contract export, pin and verification

From backend (locked dependencies):

```powershell
uv sync --locked --group dev
uv run python -m scripts.export_contract
uv run python -m scripts.export_contract --pin-frontend ../frontend/contracts
uv run python -m scripts.export_contract --check --pin-frontend ../frontend/contracts
uv run ruff check app migrations scripts tests
uv run ruff format --check app migrations scripts tests
uv run mypy app
uv run python -m pytest -q --strict-markers
```

For real PostgreSQL tests, use the disposable database setup in backend/README
and TEST_DATABASE_URL/TEST_ADMIN_DATABASE_URL. Windows async PostgreSQL uses the
documented SelectorEventLoopPolicy. The export takes the actual registered
routes, traverses only reachable component schemas, and emits sorted UTF-8 JSON
with a stable newline. No project-specific environment values or timestamps are
included. Keep the same version and tag reference for the identical contract.
For a future contract change, review compatibility and increment the contract
version if the published interface changes; a breaking API change requires
explicit versioning. Never edit generated artifacts by hand.

From frontend:

```powershell
pnpm install --frozen-lockfile
pnpm contract:generate
pnpm contract:check
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

The pinned openapi-typescript version generates both sets of types and the
fixture-generation script checks SHA-256, the version, status markers and byte
equality with the backend when both workspaces are present. Frontend and backend
CI run reproducibility checks. The frontend install and generated type check can
also run independently from its pinned snapshot.

## Frontend integration

The profile client derives its account view from generated GET and bootstrap
response types, exposes only implemented methods, sends same-origin credentials,
X-Request-ID, no-store and the required unsafe-method header, and handles
cancellation, timeouts, authentication, safe field validation, conflicts, rate
limits and service unavailability. It retries profile creation only on a typed
BOOTSTRAP_REQUIRED response. The gateway independently verifies Supabase
identity, requires exact origin for unsafe calls, forwards bearer credentials
server-side, checks the response subject, returns only the account projection and
disallows redirects/draft routes. Tokens and private cache entries remain out
of client-managed persistence.

The account page uses this client to load or bootstrap a real profile and
displays loading, ready and safe error states. For a real proof, start the
isolated Supabase stack, backend and production-built frontend using
[the Phase 3.4 security setup](security.md), then run:

```powershell
# In backend, use the Phase 3.4 proof environment and database URLs:
uv run python -m scripts.probe_auth

# In frontend, with APP_ENV=local and the proof servers running:
$env:APP_ENV="local"
$env:ANI_RUN_AUTH_PROOF="true"
node scripts/probe-contract.mjs
```

The second command invokes the same generated-type API client against the real
gateway, with fictional user registration, typed profile bootstrap, repeated
reads, correlation IDs and logout. No session values are printed.

## Phase 4 fixture handoff

`createFixtureService` provides generated, typed synthetic dashboard, anime
catalogue, all reading classifications, details, library, progress, activity,
collections and analytics. Explicit loading/error scenarios and an empty
library are provided. Unknown totals, ongoing/complete media, fractional
chapter labels, disabled capabilities and missing artwork are included.
`/fixtures/cover-placeholder.png` is a local original neutral cover placeholder.

Use this service only with APP_ENV=local or test and DEV_FIXTURE_MODE=true.
NODE_ENV=production and preview/production APP_ENV reject fixture opt-in.
The service clones returned records, makes no calls and exposes no fake API
route. A failed real request must remain a visible error; synthetic fixtures
are a deliberate separate mode. The default account flow always uses the
real authenticated API client. Future Phase 4 screens should consume the
generated draft types through the fixture service and preserve the approved
Midnight Violet UX. Implement actual business commands only in their assigned
phases. Hosted deployment and email verification remain gated.

Tool reference: https://openapi-ts.dev/cli

## Phase 3.6 patch

Contract 1.0.1 adds HTTP 408 REQUEST_TIMEOUT and 413 PAYLOAD_TOO_LARGE to the bootstrap operation, preserving the existing route and schemas. Backend and frontend checks regenerate matching artifacts. The 1.0.0 release reference remains historical. Real typed frontend gateway verification passed.

## Phase 5 actual contract (v1.1.0)

The earlier inventory above is historical. The actual snapshot includes the private profile, manual catalogue, library, session, progress, dashboard and activity routes listed in the [Phase 5 report](phase5-report.md). The generated gateway allowlist follows the actual methods and UUID paths. Unimplemented draft endpoints are still absent from the live contract. Mutating requests require verified Auth and revision/operation identities as applicable. DELETE library requires an explicit confirmation query. Read-only results and errors are private, no-store.

## Contract v1.2.0 — gated provider candidates

The actual authenticated API adds two candidate routes. They return PROVIDER_DISABLED (503)
in the normal runtime until documented permission and actual provider behavior are verified.

| Method | Path | Contract |
|---|---|---|
| GET | /v1/catalog/candidates | query, media_type, offset (0–40), limit (1–10); CandidatePage |
| GET | /v1/catalog/candidates/{provider}/{source_type}/{source_id} | Exact source identity; CatalogueCandidate |

A candidate has no internal title UUID. Kitsu uses anime or manga as the resource namespace,
with the normalized reading subtype in reading_type. SourceReference accepts a validated Kitsu
numeric ID. Provider ratings are an optional community_rating value and scale. The personal
rating remains on LibraryEntry. Candidate artwork URLs are null pending rights. The existing
POST /v1/library candidate command returns PROVIDER_DISABLED until storage is approved,
and canonical title addition and manual creation still work.

Capabilities includes automatic_discovery and candidate_import alongside kitsu (false).
The frontend uses these flags to decide whether to fetch candidate results or permit an add.
Private responses use no-store, and the gateway validates route and query identities and
requires verified Auth. The development-only mock proof can exercise candidate routes
through an injected synthetic adapter.

The new snapshots are pinned to api-contract-v1.2.0 and backend version 0.2.1.

## Contract v1.3.0 - core acceptance audit

ActivityEvent adds nullable unit_id and unit_kind and an undo_eligible flag derived from the current per-session unit projection. Dashboard adds completed_sessions to distinguish completed passes from library titles with completed status. These are additive response fields. Existing paths, mutation bodies, access gates and database schema are retained. Backend version 0.2.2 and generated frontend artifacts are pinned together.

## Contract v1.4.0 - advanced tracking

Private unit create/edit and range preview are operational. ProgressCommand adds explicit range, batch skip/clear, date correction, operation reversal, optional note and confirmed historical-session actions. Session, Unit and ActivityEvent add independent volume, edition, completion precision and event provenance fields. ActivityQuery adds filters and switches activity paging to an opaque recording-time/UUID cursor. Dashboard distinguishes currently completed library status, distinct historical completed titles and all completed sessions. See the [Phase 6A report](phase6a-report.md) for paths and revision semantics.

## Contract v1.5.0 - library organization, franchise and calendar

Adds authenticated collection/tag CRUD and membership routes, /v1/library/bulk, private franchise/relationship operations, manual release routes and gated metadata refresh status. Library filters accept favorite, tag_id and collection_id. All writes require verified identity and operation IDs, with target and affected entry revisions for membership/batch commands. Provider refresh reports current availability, missing fields and discrepancies without performing unauthorized requests. The gateway admits only the implemented paths/methods and bounded query parameters. See the [Phase 6B report](phase6b-report.md).
