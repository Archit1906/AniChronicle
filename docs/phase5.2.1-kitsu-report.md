# Phase 5.2.1 — Kitsu integration report

## Status

Offline adapter, normalized candidate contract and synthetic frontend integration are implemented.
Live Kitsu permission is PENDING. The official API documentation and server schemas describe
technical access but the service terms are inaccessible. The terms page showed a security
verification challenge. No live catalogue or artwork requests were made.

| Permission | Status |
|---|---|
| Independent tracking and metadata display | Pending |
| Caching, database storage and external IDs | Pending |
| Normalization, artwork use and attribution rights | Pending |

The evidence and exact technical references are in the [provider policy register](providers/decision-register.md).

## Technical implementation

- Mock-only async Kitsu adapter on the existing MetadataProvider interface.
- Public JSON:API anime and manga lookup, exact resource identity, categories and genres,
  paginated anime episodes and related media using included-resource linkage.
- Explicit subtype mapping for manga, manhwa and manhua, with unknown and other reading
  formats classified as unclassified. Source identities always use anime/manga namespaces.
- Null unknown fields, separate final and reported counts, episode duration, reading
  counts, source rating on its 100-point scale, transient poster/banner references.
- Bounded query, pagination, timeouts, response size, retries and cooldown. No redirects,
  credential exchange, provider account calls, image retrieval or provider data retention.
- Kitsu-first mock registry with Wikidata fallback and source-exact detail handling.
- Authenticated candidate search and detail routes, API contract 1.2.0, backend 0.2.1,
  maintained gateway allowlist and generated schemas. Candidate projection retains
  provenance and never creates a fake internal ID.
- Existing Discover styling, poster placeholders, detail dialog, media filter,
  community rating label and separate explicit import capability. Manual library
  commands continue independently.

No database schema or data migration was needed. Existing UUIDs, RLS, tracking sessions,
operation receipts and personal history are preserved. The candidate import route rejects
unapproved source additions. No Kitsu IDs, metadata or raw responses are written to the DB.

## Test evidence

| Check | Result |
|---|---|
| Kitsu synthetic adapter and authenticated candidate API | 31 passed |
| Complete backend suite with isolated PostgreSQL | 136 passed, zero failures/skips |
| Frontend tests | 22 passed, zero failures/skips |
| Ruff lint/format, mypy, ESLint, TypeScript and pinned contract | Passed |
| Next production build and Authenticated production smoke | Passed |
| Isolated Auth and synthetic candidate UI browser proof | Passed |
| Normal runtime live-provider gate | Passed, all external discovery/import flags false |
| Actual Kitsu live catalogue behavior | Pending, no live requests |

The browser proof used a disposable real Auth database, original mocked titles and a
mock-only backend adapter. It tested search, anime and reading metadata, detail results,
provider community rating and the disabled import action. The external provider outage
did not disturb saved manual tracking. The browser made zero requests to Kitsu or its
media domain. The ordinary production browser smoke used the normal disabled provider.

To reproduce the synthetic UI proof, follow the isolated local Auth setup in
[security.md](security.md#reproducible-isolated-real-supabase-proof) with port 55435
and the example backend environment for port 8304. Start the mock-only server instead
of the ordinary API:

```powershell
$env:ANI_RUN_KITSU_UI_PROOF='true'
uv run python -m scripts.run_kitsu_ui_proof
```

Start the frontend on 127.0.0.1:3304 using the same Auth proof environment. Then run
from the frontend workspace:

```powershell
$env:ANI_RUN_KITSU_UI_PROOF='true'
$env:APP_ENV='local'
node scripts/probe-kitsu.mjs
```

The proof server refuses other databases and origins and has no real Kitsu network
transport. Stop the disposable proof services after testing.

## Remaining permission-dependent work

Verify the current Kitsu terms or obtain written authorization for the intended
independent tracker and specific fields, storage, cache, artwork and attribution.
After that, implement only approved retention and canonical import operations,
perform bounded live searches for anime, manga, manhwa and manhua, record observed
coverage and missing fields, and enable only approved capabilities. Existing local
Wikidata proof remains within its prior scope. MyAnimeList remains disabled.

Normal user workflow continues through the real manual tracker.
