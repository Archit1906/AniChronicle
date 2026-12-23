# Engineering foundation — architecture notes

Confirmed baseline: Next.js + TypeScript + FastAPI + PostgreSQL + Supabase Auth
(later), free-first, deterministic recommendation later, no paid AI. Original
specifications remain in the owner's saved files; this public repository includes
only implementation notes and original synthetic fixtures. No personal library
data is committed.

## ADR-001 Workspace arrangement
The supplied public, initially empty AniChronicle repository replaces the
previous proposed two-repository layout for this implementation. Keep independent
frontend/backend lockfiles and CI jobs; split into separate repositories later
if the owner requests it.

## ADR-002 Database and auth boundary
Domain schema `ani` is private; migrations own tables via `ani_migrator`.
Runtime role `ani_app` is non-owner, NOSUPERUSER and NOBYPASSRLS. Forced RLS
uses a transaction-local subject after verified identity, with no private rows
visible with missing scope. Composite foreign keys, immutable identity triggers,
private unit ownership, partial unique keys and append-only runtime progress
event privileges provide additional checks. Restricted security-definer trigger
functions use fixed search_path, qualified table names and no public execute.
The runtime credential is trusted solely by our backend, not client-exposed;
RLS is defense in depth, not JWT verification. Schema version readiness is
exposed by a restricted function without exposing the migration schema.

Plain local PostgreSQL fixtures use UUID profiles independent of managed auth.
Phase 3.4 adds explicit Auth-user FK provisioning in an actual Supabase Auth
database and verified identity before private profile operations. Hosted
deployment fails closed at settings validation. Specified extended tables, domain
transaction services and account deletion remain later work.

## Core ER diagram

```mermaid
erDiagram
  profiles ||--o{ library_entries : owns
  profiles o|--o{ media_titles : owns_manual
  media_titles ||--o{ external_identifiers : identifies
  media_titles ||--o{ media_units : contains
  media_titles ||--o{ media_genres : classifies
  genres ||--o{ media_genres : defines
  media_titles ||--o{ media_relations : relates
  media_titles ||--o{ library_entries : tracks
  library_entries ||--o{ tracking_sessions : passes
  profiles ||--o{ sync_operations : receipts
  tracking_sessions ||--o{ progress_events : records
  sync_operations ||--o{ progress_events : identifies
  tracking_sessions ||--o{ unit_progress : projects
  media_units ||--o{ progress_events : references
  media_units ||--o{ unit_progress : references
```

Migrations 0001–0004 represent core schema only. Ratings use unconstrained
numeric scale plus exact half-step check, so invalid values cannot round into
valid scores. Fractional chapter labels are strings. Unknown totals and dates
are nullable; dates have explicit precision. Runtime event updates/deletes
are forbidden. Complete progress commands, atomic event/projection updates,
idempotent result replay and revision conflict logic still belong to Phase 5;
schema alone does not implement those behaviors.

## ADR-003 Provider boundary (Phase 3.3)

The [provider decision register](providers/decision-register.md) authorizes
Wikidata's CC0 structured data for bounded local development only. Disabled
(default), synthetic fixture and opt-in Wikidata adapters implement the same
normalized protocol and explicit capabilities. No source data is stored in
PostgreSQL and no account data is transmitted. Identity combines provider, media
kind and source ID. Future catalogue ingestion requires authenticated selection,
source provenance and explicit ambiguity handling. Missing totals remain null.
No public business endpoints or production/preview support are enabled by this
decision. Local-only proof routes are separate from the Phase 3.5 API contract.

## ADR-004 MyAnimeList permission-gated offline adapter (Phase 3.3.1)

MyAnimeList permission and official endpoint details remain PENDING. `Settings`
rejects MAL live opt-in, permits only the fixed HTTPS v2 origin and stores the
Client ID as a secret. The provider registry requires explicit test mode and a
synthetic HTTP transport to select the adapter. The existing Wikidata provider
remains independently selectable under its approved local-development rules.

The adapter implements the existing `MetadataProvider` protocol and local
FastAPI proof routes. The canonical candidate contract is extended with optional
synopsis, partial dates, reported reading counts, genres, authors/studios and
source popularity/rank. Covers remain null. Source identity uses the provider,
media kind and numeric ID; same-name candidates are never merged and duplicate
identities within a page are removed. There are no migrations, persistent
metadata changes or credential-bearing frontend calls.

The mock client uses a server-side request header, no redirects, bounded response
size, finite per-attempt timeout, at most two attempts on transient failure and
serialized rate-limit cooldown with Retry-After. It retains no MAL metadata.
An injectable mock Wikidata fallback handles unavailable/throttled search and
unsupported media. Source-specific detail never substitutes another provider's
identifier. Incomplete results retain their original provenance and null fields.
Manual title creation and user tracking remain planned as in the earlier ADRs.
Any live MAL selection requires a new verified permission decision, official
parameter review and bounded live smoke test using a legitimate registered key.

## ADR-005 Verified identity and private same-origin gateway (Phase 3.4)

Supabase Auth is the sole issuer of user sessions. The FastAPI verifier binds
asymmetric JWT verification to the configured project issuer and audience,
allowlisted algorithms and bounded JWKS cache. Legacy HS256 is supported only
against local Auth through its server-side user verification endpoint. Private
database operations derive their UUID from verified claims, assert the actual
runtime role and use the existing transaction-local RLS scope. The `profiles`
primary key and PostgreSQL `ON CONFLICT DO NOTHING` make bootstrap concurrent-safe.

The existing migration chain remains frozen. A separate managed Auth linking
SQL step validates the FK to `auth.users(id)` and removes direct domain access
for Supabase API roles. This step runs only in a database that contains Auth.
The plain disposable PostgreSQL fixture database keeps its original schema.

Next.js 16 uses `proxy.ts` and official Supabase SSR cookie handling. The minimal
account route verifies user identity, and the gateway separately checks the
session before forwarding the access token to two explicit FastAPI routes. The
backend verifies the token independently. The same-origin unsafe-method checks,
safe redirects, timeout, correlation ID and private no-store behavior apply
before domain responses reach the browser. Metadata provider availability is
independent of identity. See [security and local verification](security.md).

## ADR-006 Versioned API contracts and generated frontend integration (Phase 3.5)

The actual six foundation endpoints generate an OpenAPI 3.1 snapshot with
Supabase bearer authentication, typed success and error envelopes, and an
explicit contract version. The separately exported draft document defines
future business schemas and validated examples, without registering their
routes. The local metadata engineering proof retains its existing bounded
contracts outside the foundation snapshot. Backend and frontend share a
byte-identical pinned snapshot and SHA-256 version manifest; CI checks exported
and generated artifacts for drift. TypeScript account views derive from
generated path response types and call only the verified same-origin gateway.
Development fixtures are explicit, fictional and typed from validated draft
examples, and have no automatic fallback or production route. See the
[API contract and integration guide](api-contracts.md).

## ADR-007 — Phase 3.6 verification boundary

Preserve the independently installable workspaces and existing migration history. `ani_migrator` must be the actual migration role; readiness verifies restricted `ani_app` privileges and schema revision. Autogeneration is restricted to the `ani` schema and excludes only the reviewed, externally provisioned Auth-user FK. Contract 1.0.1 adds bounded bootstrap errors. Auth form and gateway body reads are bounded; logs avoid sensitive exception details. [Database recovery](database-and-backup.md) and [verification](verification-report.md) document the isolated proof. Owner confirmation of ADR-001 was an acceptance gate; the owner confirmed the current single repository arrangement before Phase 4.

## ADR-008 — Phase 4 workspace and fixture boundary

The owner confirmed ADR-001 and approved representative high-fidelity desktop/mobile light/dark previews before frontend implementation. Workspace pages require the existing verified Supabase identity in both the protected proxy and server layout. The server alone invokes the explicitly gated fixture service, passing typed data to a session-memory React context. Without fixture opt-in, connected account pages render honest unavailable states. Fixture data is never a real-API fallback. Theme and device appearance preferences are local; no new backend domain endpoints or migrations are introduced. Browser tests use a real isolated Auth stack. The document referrer policy permits same-origin referrers so genuine browser form POSTs retain an Origin header; the exact origin/Fetch Metadata check and API no-store policy remain intact.

## ADR-006 Kitsu candidate boundary (Phase 5.2.1)

Kitsu is the preferred provider candidate. JSON:API anime/manga namespace and explicit
subtype classification are separate, so correcting a reading classification does not change
external resource identity. The adapter uses the existing normalized protocol and transient
source records. The official schema documents categories, genres, episode number, length,
dates and related-resource linkage. Known final totals require completed status.
Reported counts and community score retain their original meaning and scale.

The transport permits only injected synthetic HTTP responses, fixed HTTPS origin,
GET routes, a bounded payload and offset, two attempts for transient errors, and
rate-limit cooldown. Server-supplied continuation and artwork URLs are never fetched.
The existing registry's preferred/fallback provider handles search availability and
source-exact details, units and relations. Kitsu is preferred over mock Wikidata in tests.
Manual tracking uses its own PostgreSQL transactions and cannot depend on provider availability.

Candidate search and detail project into a separate Phase 5 contract without a fake UUID.
The gateway requires verified authentication, fixed routes and bounded queries. Discover
renders a candidate only when automatic_discovery is true and passes the source reference
to the existing library command only when candidate_import is true. Both flags are false
in the ordinary runtime. Community ratings and ownership data remain separate. Fallback
poster cards remain in use.

The existing shared catalogue policy and RLS stay intact. Actual provider ingestion requires
confirmed data storage/retention rights and a reviewed canonical identity admission service
that uses the existing unique external identifier and preserves current UUIDs. Client
candidate fields must be verified from the approved provider before any persistence.
No schema migration was required for this permission-gated release.

## ADR-009 Phase 6A advanced tracking

Private unit descriptions and explicit ordering extend the existing immutable identity. Edition-specific units remain extra units, so canonical progress cannot double-count an edition. Unit correction writes only owner-private rows and invalidates the owner's session revisions. The event ledger adds a previous-completion reference and private note. Date correction appends a same-state event, and reversal reinstates the original effective completion pointer. Batch range review uses the same selection logic as the commit; all changed units, projections and the operation receipt share the owner transaction.

Activity filtering derives calendar dates from the account time zone for instants, preserves date-only values and keeps unknowns separate. Recording-time/UUID keyset cursors keep page boundaries stable across newly recorded events.

## ADR-010 Phase 6B organization and schedules

Collections, tags and their membership rows reference owner and library identities through compound FKs. Organizational deletes affect associations only. Private franchises link canonical title IDs with existing media_relations and explicit provenance. Manual release events preserve a stable ID, certainty, state, date precision and prior reschedule date. The account-local calendar derives a date from an instant using the user's IANA timezone and preserves date-only/unknown values. Passed scheduled dates do not prove availability. The owner lock, revisions and operation receipts apply to all new writes, with whole-batch rollback on conflict.
