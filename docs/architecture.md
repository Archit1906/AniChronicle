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

Local schema uses UUID profiles independent of managed auth; no real auth
provider is configured until 3.4. Supabase-specific provisioning and auth FK,
email recovery and step-up must be tested in 3.4. Hosted deployment currently
fails closed at settings validation. Specified extended tables, domain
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
