# Authentication and threat boundary — Phase 3.4

## Verified local architecture

Supabase Auth issues credentials and sessions. Next.js uses the official
`@supabase/ssr` server client and Next.js 16 `proxy.ts`. All credential handling
on the AniChronicles side occurs in server routes; cookies use HttpOnly,
SameSite=Lax and Secure when the configured origin is HTTPS. Each protected
page verifies identity with Auth. Its same-origin gateway verifies the user
before obtaining a bearer token. FastAPI independently validates that token
against its trusted project, and uses the verified UUID for all private SQL.

```mermaid
sequenceDiagram
  participant B as Browser
  participant N as Next.js SSR and gateway
  participant A as Supabase Auth
  participant F as FastAPI
  participant P as PostgreSQL (ani_app)
  B->>N: POST sign in / register (same origin)
  N->>A: Official Auth password flow
  A-->>N: User session
  N-->>B: HttpOnly session cookies + fixed redirect
  B->>N: GET /account
  N->>A: Verify user / refresh session
  B->>N: GET /api/v1/me
  N->>A: Verify user
  N->>F: Bearer access token, request ID
  F->>A: Fetch trusted JWKS when required
  F->>P: Check restricted role, set verified UUID in transaction
  P-->>F: Owner-scoped profile
  F-->>N: Typed response, no-store
  N-->>B: Minimal private profile, no-store
```

Bootstrap accepts an empty command, inserts exactly one profile per verified
subject with database defaults, and returns the existing profile for concurrent
or repeated calls. A missing profile returns 409 BOOTSTRAP_REQUIRED. An inactive
profile returns 403. The gateway returns only the profile fields needed by the
foundation UI. There are no library, progress, account deletion or public
catalogue endpoints enabled by this phase.

The published development metadata routes remain local-only; Wikidata and
manual-entry planning do not participate in authentication. MAL permission
is PENDING and its live flag remains forbidden.

## Environment settings

Backend (.env or process environment):

| Variable | Default / local proof value | Purpose |
|---|---|---|
| APP_ENV | local | Local or test authentication; deployed environments gated |
| SUPABASE_URL | empty / http://127.0.0.1:54321 | Trusted Auth project origin, HTTPS or local loopback |
| SUPABASE_JWT_ISSUER | empty / http://127.0.0.1:54321/auth/v1 | Exact issuer derived from configured project |
| SUPABASE_JWT_AUDIENCE | authenticated | User-token audience |
| SUPABASE_JWT_ALLOWED_ALGS | ES256,RS256 | Explicit asymmetric algorithms; HS256 only for legacy loopback with server verification |
| SUPABASE_PUBLISHABLE_KEY | empty | Optional public/anon API key, required only for legacy local server verification |
| DATABASE_URL | local restricted ani_app | Domain runtime connection |
| MIGRATION_DATABASE_URL | local ani_migrator | Migration/provisioning only |
| MAL_API_ENABLED | false | Permission gate remains PENDING |

Frontend (.env.local or server process environment):

| Variable | Local proof value |
|---|---|
| APP_ENV | local |
| APP_ORIGIN | http://127.0.0.1:3304 |
| BACKEND_API_BASE_URL | http://127.0.0.1:8304 |
| NEXT_PUBLIC_SUPABASE_URL | http://127.0.0.1:54321 |
| NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY | Generated disposable anon key |
| DEV_FIXTURE_MODE | false |

A publishable/anon key is for ordinary Auth client access; admin and service
role keys are forbidden in the frontend. Local app and backend origins must be
loopback. HTTPS, exact origin matching and secure cookies are required for any
future hosted deployment. Both backend and frontend retain hosted fail-closed
configuration until the deployment/auth provisioning gate is explicitly opened.

## Reproducible isolated real Supabase proof

The `backend/compose.auth.yaml` project starts official Supabase GoTrue
v2.199.0, PostgreSQL 16 and a loopback-only Nginx Auth path gateway. Its
PostgreSQL data is temporary. The app's normal domain database container is
separate. The proof Auth role owns its own schema and does not receive domain
permissions. The generated signing key authenticates real local GoTrue
sessions. Email auto-confirm is enabled solely in this isolated test stack
(no SMTP, no password-recovery email). Use only original fictional accounts.

Run from backend in PowerShell:

```powershell
uv sync --locked --group dev
uv run python -m scripts.init_auth_proof
docker compose --env-file .env.auth-proof -f compose.auth.yaml up -d --wait
$env:MIGRATION_DATABASE_URL="postgresql+psycopg://ani_migrator:local_migration_password@127.0.0.1:55435/anichronicles"
uv run alembic upgrade head
Get-Content -Raw sql/link-supabase-profiles.sql | docker compose --env-file .env.auth-proof -f compose.auth.yaml exec -T db psql -U postgres -d anichronicles -v ON_ERROR_STOP=1
```

`init_auth_proof` creates the ignored `.env.auth-proof` file exclusively;
it does not overwrite existing generated keys. Save credentials only in
uncommitted environment files or process environment. The Auth-user FK SQL
is a one-time controlled provisioning step after core migrations in a database
containing `auth.users`. It validates all existing profile references and
restricts direct domain access by `anon`, `authenticated` and `service_role`.
The normal plain PostgreSQL fixture database must not run this Auth-specific step.

Start FastAPI in the same backend terminal:

```powershell
Remove-Item Env:MIGRATION_DATABASE_URL
$env:APP_ENV="local"
$env:DATABASE_URL="postgresql+psycopg://ani_app:local_app_password@127.0.0.1:55435/anichronicles"
$env:SUPABASE_URL="http://127.0.0.1:54321"
$env:SUPABASE_JWT_ISSUER="http://127.0.0.1:54321/auth/v1"
$env:SUPABASE_JWT_ALLOWED_ALGS="ES256"
$env:METADATA_PROVIDER="none"
uv run python -m scripts.run_api --port 8304
```

In another terminal from frontend, run:

```powershell
pnpm install --frozen-lockfile
$env:APP_ENV="local"
$env:APP_ORIGIN="http://127.0.0.1:3304"
$env:BACKEND_API_BASE_URL="http://127.0.0.1:8304"
$env:NEXT_PUBLIC_SUPABASE_URL="http://127.0.0.1:54321"
$anon=Get-Content ../backend/.env.auth-proof | Where-Object { $_ -like "ANI_AUTH_ANON_KEY=*" }
$env:NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=($anon -split "=",2)[1]
pnpm build
pnpm start --hostname 127.0.0.1 --port 3304
```

Open the local application at http://127.0.0.1:3304/login. Alternatively,
execute the repeatable proof in a third terminal from backend:

```powershell
$line=Get-Content .env.auth-proof | Where-Object { $_ -like "ANI_TEST_PG_PASSWORD=*" }
$pw=($line -split "=",2)[1]
$env:TEST_ADMIN_DATABASE_URL="postgresql+psycopg://postgres:${pw}@127.0.0.1:55435/anichronicles"
$env:MIGRATION_DATABASE_URL="postgresql+psycopg://ani_migrator:local_migration_password@127.0.0.1:55435/anichronicles"
$env:TEST_DATABASE_URL="postgresql+psycopg://ani_app:local_app_password@127.0.0.1:55435/anichronicles"
$env:APP_ENV="local"
$env:ANI_RUN_AUTH_PROOF="true"
uv run python -m scripts.probe_auth
```

The smoke script requires explicit opt-in and the proof's fixed loopback
addresses. It generates two fictional email/password accounts, verifies real
sign-up/sign-in/logout and refresh through the Next.js gateway, checks the Auth
FK and shared/private RLS behavior, and prints only outcomes. Stop both app
servers and run `docker compose --env-file .env.auth-proof -f compose.auth.yaml down`
when finished; the disposable proof database is lost on stop.

## API foundation

| Method | Path | Authentication and response |
|---|---|---|
| GET | /v1/me | Valid user token; 200 owned profile or 409 bootstrap required |
| POST | /v1/me/bootstrap | Valid user token, empty command; 200 owned profile |
| GET | /api/v1/me | Verified SSR session; gateway forwards bearer to FastAPI |
| POST | /api/v1/me/bootstrap | Verified SSR session, exact Origin and X-Ani-CSRF: 1, empty body |
| POST | /auth/login, /auth/register, /auth/logout | Same-origin form with fixed safe redirects |
| GET | /auth/callback | PKCE exchange using the Auth session verifier and fixed redirect |

Private errors contain a stable code, safe message and correlation UUID.
Authentication errors return 401; temporary service errors 503. Responses use
private no-store headers, and the gateway does not forward raw upstream errors,
redirects or internal fields. The public catalogue and tracking capability flags
remain disabled.

## Threat model and controls

| Threat | Implemented control and verification |
|---|---|
| Forged, expired or wrong-project JWT | Signature, issuer, audience, expiry, nbf, iat, authenticated role, nonanonymous flag, UUID subject/session ID verified; signed negative tests |
| Algorithm substitution / unknown key | Trusted ES256/RS256 allowlist; fixed JWKS URL, 5-minute cache, bounded fetch/size, 5-second refresh cooldown, unknown keys fail closed; rotation tests |
| Legacy signing key | Explicit local-only HS256 via trusted Auth user verification, matching UUID and verified claim validation; mock coverage |
| Cross-account ID manipulation | Ownership derives from verified identity; profile command rejects extra fields and query params; RLS, grants, composite constraints and scope tested in both directions |
| Scope leakage / raw database access | Transaction-local parameterized scope; actual runtime role must be ani_app and lack bypass privileges; pooled reuse and unauthorized roles tested |
| CSRF and unsafe redirect | Exact configured Origin, fetch metadata and gateway custom header, same-site cookies, fixed PKCE callback and post-auth redirects |
| SSRF / arbitrary proxy | Fixed configured upstream URL; route/method allowlist, response bound, timeout, redirect disabled; no arbitrary proxy path or destination |
| Secrets / cached data | HttpOnly cookies, no client domain token, server-only bearer forwarding, safe errors, private no-store, no offline persistence, full-page sign-out and restored-page revalidation |
| XSS and clickjacking | React escaped profile data, form-action/base-uri/frame-ancestors CSP, nosniff, no referrer; broader CSP and production audit remain deployment work |
| Resource abuse and operations | Bounded token size, JWKS size/TTL/fetch timeout and gateway response size; production rate limits and provider quota/alerting require deployment validation |

## Owner setup and future security gates

For a hosted Supabase project, the owner must choose a project and confirm
its asymmetric JWT signing keys, publishable key, HTTPS application origin
and exact callback allowlist. Provision the restricted migration/runtime roles
and the private `ani` schema without exposing it through the Supabase Data API.
Verify TLS, managed connection pooling, restrictive grants, the Auth FK and
two-account behavior in that isolated preview before opening the hosted gate.
No service-role key is used for ordinary auth or domain work.

Verify the SMTP provider, sender identity, quotas and redirect templates before
enabling real email confirmation or password recovery in a hosted project.
The local proof auto-confirms fictional email accounts, so those email delivery
and recovery paths remain unverified. For email callback testing use a local
mail catcher or verified isolated sender; test PKCE with a fresh session.

Future account deletion must require recent authentication, provide a clear
warning and export opportunity, move the profile to deletion_pending, revoke
normal sessions and idempotently remove owned records/caches/uploads before
deleting the Auth user through a dedicated administrative worker. Preserve shared
catalogue and reconcile partial failures across Auth and the database. The FK
uses RESTRICT to prevent accidental cascade and leaves deletion architecture
for the designated future phase. Define backup retention, purpose limitation,
privacy/export policy and minimal deletion audit before hosted release.

Refresh-token rotation and sign-out use Supabase Auth. Asymmetric JWTs remain
valid until expiry unless the issuer key is revoked and caches expire; sensitive
future actions need fresh authentication or verified step-up and appropriate
server-side session revocation. Rotate compromised project keys, purge the JWKS
cache (restart the API workers after controlled rotation), replace leaked
credentials, and follow issuer standby/revocation timing. Keep migration and
administrative credentials in separate audited environments. Never grant the
runtime role ownership, BYPASSRLS, admin privileges or direct Auth-table access.

## Sources

- Supabase SSR integration and Next.js: https://supabase.com/docs/guides/auth/server-side/creating-a-client
- Supabase JWT verification and claim reference: https://supabase.com/docs/guides/auth/jwts and https://supabase.com/docs/guides/auth/jwt-fields
- Supabase self-hosted Auth configuration: https://supabase.com/docs/guides/self-hosting/auth/config
- Supabase official Auth container configuration: https://github.com/supabase/supabase/blob/master/docker/docker-compose.yml

## Phase 3.6 audit

Real local two-user Auth proof passed registration, login, logout, refresh, idempotent bootstrap, CSRF, unsafe redirect and allowlist rejection, restricted DB access and pool isolation. Backend tests cover invalid JWTs, signature/issuer/audience/expiry/subject/key handling, SQL rollback and RLS. Added request/response limits, safe error logging, hidden SQL parameters, restricted readiness and migration role checks. Secret scan reports redacted findings by path/category; dependency audits are clear after the PostCSS override. See [verification evidence](verification-report.md) and [risk register](risk-register.md). Hosted Auth confirmation/recovery, managed connection and monitoring, production CSP, backup/retention and hosted log/caching checks remain a closed deployment gate.

## Phase 5 threat boundary verification

Verified Auth subject is the sole owner source. Gateway routes are fixed methods and UUID paths with bounded bodies, private no-store responses and same-origin mutation checks. User-supplied ownership is absent from core commands. The runtime role uses forced RLS; owner mutation locking, revision checks, and operation fingerprints prevent overwrites or duplicate event application. PostgreSQL regressions tested account and session isolation. The independent real-browser proof denied an outsider title ID. See [Phase 5 report](phase5-report.md).

### Phase 5 acceptance audit

The existing authenticated owner scope, RLS and transaction-local identity are retained. Regression coverage includes owner-serialized concurrent writes, atomic rollback, duplicate operation retry and revision conflicts. The audit uses synthetic accounts and isolated local databases. External provider gates remain closed. See the [completion report](phase5-completion-report.md).

## Phase 6A advanced tracking boundary

Unit create and correction require verified ownership of an existing non-archived entry; patch additionally requires ownership of the specific private unit. Shared rows stay protected by RLS. Batch and operation undo validate unit/session references, revision and latest event eligibility before committing; any failure rolls back. The gateway allowlist adds only the operational unit-write and range-preview routes and bounded activity filters. The event ledger remains append-only to the runtime role.

## Phase 6B organization boundaries

Private collections, tags, franchises and release schedules use forced RLS. Compound owner references prevent cross-account membership even in direct runtime-role SQL. The database validates private title visibility for franchise/release foreign keys. Collection and tag delete only remove associations and invalidate affected entry revisions. Batch commands validate every selected entry and target revision, then commit or roll back with the operation receipt. The authenticated gateway checks exact paths, query fields and Origin/CSRF. Spoiler and content controls affect presentations within the user's authenticated account.
