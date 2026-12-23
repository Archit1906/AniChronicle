# Phase 6B - Library organization, franchises and release tracking

## Scope

**Local Phase 6B manual-feature acceptance verified.** Live provider and hosted release remain gated.

Phase 6A baseline commit `0f5923b94611c2ece920091574d725432815ae39` was verified with 145 PostgreSQL/backend tests and 23 frontend tests before the changes. The original master, UI/UX and engineering specifications were reviewed alongside AGENTS.md and prior reports. The approved Midnight Violet interface, private tracking ledger, source identities, operation receipts and account ownership are retained.

| Requirement | Delivered behavior |
|---|---|
| Favorites | Persistent independent favorite flag, card/entry controls, favorites view, filters and sort. Idempotent duplicate writes are no-ops. |
| Collections | Private named mixed-media collections, descriptions, rename/delete, unique membership, search and media/sort/grid/list views. Removing a collection or membership preserves titles and tracking. |
| Tags | Private normalized unique names, create/rename/delete, multiple tags per entry, assignment/removal, library filtering and counts. Tags are separate from metadata genres. |
| Batch management | Selection with page-aware select-all, reviewed status/favorite/collection/tag actions, at most 100 entries per transaction, explicit affected and unchanged counts. |
| Franchises | Private named groups and manual previous/next season, prequel/sequel, side story, spin-off, special/movie, adaptation, alternative and related links. Per-title progress, separate comparable episode/chapter/volume totals, unknowns, provenance and relationship correction/removal. |
| Calendar | Month and week agenda, media and tracked-title filters, manual scheduled/confirmed/tentative/unknown entries, rescheduling with previous date, cancellation, explicit time precision and account-local dates. No inferred availability. |
| Metadata refresh | Read-only availability/missing-field and mismatch report, provenance and last successful provider refresh, explicit gated refresh request. Approved live provider storage/refresh remains unavailable. |
| Spoilers | Saved spoiler and content-visibility preferences, opt-in synopsis/related-title reveal, explicit unknown content rating, optional manual content classification and appropriate title filtering. |

## Database

Migration `0007_library_organization` is additive. It creates seven tables: collections, collection_items, tags, entry_tags, franchises, franchise_titles and release_events. Each has forced RLS and distinct owner scope. Compound foreign keys enforce owner consistency for collection membership, tag assignment and franchise membership. A fixed-search-path function rejects private title references belonging to another account. Existing media_relations adds a nullable private-franchise reference and revision; existing media_titles adds nullable content_rating. The original title IDs, release metadata, library rows and tracking history are retained.

Collection and tag deletion cascades only to their association rows. The runtime role receives limited DELETE rights for organizational records/links, so tracking events remain append-only. Removing a franchise title or relationship removes the explicit group linkage, preserving its canonical title. Names are Unicode-normalized within the account. The owner-row lock serializes each mutation; bulk validates all entry revisions and target revision before writes. All records and the operation receipt commit together, so any invalid reference or conflict rolls back the operation.

The fresh database and the upgrade of the seeded Phase 6A database passed Alembic migration/model validation. Schema head is 0007. No existing migration is changed.

## API and frontend

Backend 0.4.0, contract 1.5.0. Generated OpenAPI and TypeScript are pinned to `api-contract-v1.5.0`.

| Route | Method and behavior |
|---|---|
| /v1/collections | GET summaries, POST create |
| /v1/collections/{collection_id} | GET details, PATCH name/description, DELETE confirmed organizational removal |
| /v1/collections/{collection_id}/items/{entry_id} | POST/DELETE revision-checked membership |
| /v1/tags | GET lists/counts, POST create |
| /v1/tags/{tag_id} | PATCH rename, DELETE confirmed removal |
| /v1/library/{entry_id}/tags/{tag_id} | POST/DELETE revision-checked tag assignment |
| /v1/library/bulk | POST atomic batch, reports affected/unchanged |
| /v1/library | GET now supports favorite, tag and collection filters |
| /v1/franchises | GET summaries, POST private group from a visible title |
| /v1/franchises/{franchise_id} | GET group with canonical titles, relationships and tracking, PATCH name |
| /v1/franchises/{franchise_id}/relations | POST private relationship |
| /v1/franchises/{franchise_id}/relations/{relation_id} | PATCH type, DELETE confirmed unlink |
| /v1/franchises/{franchise_id}/titles/{title_id} | DELETE confirmed group unlink, preserving title |
| /v1/releases | GET paginated calendar filters, POST manual schedule |
| /v1/releases/{release_id} | PATCH explicit date/status/reschedule |
| /v1/catalog/titles/{title_id}/refresh | GET metadata availability, POST revision-checked gated request |
| /v1/me | PATCH saved content visibility and existing spoiler preference |

Private route and query allowlists match the real APIs. The client reuses the authenticated workspace's revision, retry and operation-id machinery. Calendar events are manual assertions. A passed schedule is never interpreted as evidence of release; unknown dates remain null.

### Modified source areas

- Backend models and frozen migration 0007, organization/franchise/release services and authenticated router, core read models and contracts/readiness.
- Frontend collection, franchise, calendar, spoiler, title-organization and bulk controls, existing dashboard/library/title/detail/settings/discover screens, route matcher, typed gateway and responsive styles.
- PostgreSQL integration tests, frontend gateway/content-visibility tests, generated contract artifacts and browser acceptance script.
- README files, architecture, database/API notes, policy register, requirements matrix, verification report and screenshots.

Exact changed files and immutable commit ID are available through Git tag `api-contract-v1.5.0` and the corresponding GitHub commit. The repository remains a single repo with independent frontend and backend workspaces.

## Verification

- Phase 6A baseline 145 backend and 23 frontend passed.
- Five new real PostgreSQL tests cover duplicate favorite/membership, cascading deletion without tracking loss, ownership constraints, tag filtering/rename/removal, all-or-nothing stale revision, private relationships and correction, date precision/timezone/cancellation/reschedule, provider gate, metadata mismatch and spoiler preferences.
- Phase 5 and Phase 6A production-build authenticated browser regressions passed on the new implementation.
- Final PostgreSQL/backend regression: **150 passed**, zero failures/skips. Ruff lint/format, mypy, generated contract pin and Alembic model check passed.
- Final frontend regression: **25 passed**, zero failures/skips. ESLint, TypeScript, generated OpenAPI and production build passed.
- Real Auth Phase 6B production browser proof: passed. Created and favorited mixed anime/manhwa titles, logged existing progress, created collection and tag, selected and edited both, confirmed membership/filter results, removed/re-added a collection member, created manual adaptation relationship, recorded known and unknown release dates, rescheduled a release, checked spoiler and mature-content controls, verified manual refresh retained progress, authenticated again and verified the saved organization. A distinct bootstrapped account was denied access to the first account's collection and franchise. The mobile Collections screen at 390px did not overflow.
- Browser proof initially exposed ambiguous select labels and a search input selector mismatch. Explicit accessible labels were added and the proof uses the actual search field label. A foreign-account assertion now bootstraps the profile before asserting owner-scoped 404. The complete final rerun passed.
- Secret scan: zero findings in tracked files and historical blobs. The test suite retains the existing Starlette/httpx deprecation warning.

Screenshots from the verified final real Auth run use original synthetic data.

- [Collections index](phase6b-screenshots/collections-index.png)
- [Favorites](phase6b-screenshots/favorites.png)
- [Mixed collection](phase6b-screenshots/mixed-collection.png)
- [Reviewed library bulk selection](phase6b-screenshots/bulk-library.png)
- [Manual franchise](phase6b-screenshots/franchise.png)
- [Monthly release calendar](phase6b-screenshots/release-calendar.png)
- [Weekly agenda](phase6b-screenshots/weekly-agenda.png)
- [Content visibility and spoiler protection](phase6b-screenshots/spoiler-content-filter.png)
- [Mobile collections](phase6b-screenshots/mobile-collections.png)

## Provider-dependent and later scope

- Kitsu remains PENDING and disabled. MyAnimeList remains disabled. No unauthorized metadata calls, storage, release dates, artwork or provider relationships were created. Manual calendar entries are supported now. Approved live refresh, provider provenance coverage and reliable provider schedules remain gated.
- The manual release foundation stores the most recent previous schedule alongside current certainty/state. It does not send notifications, reminders or calendar exports. Those remain later scope.
- Franchise grouping is manual and private. Comparative totals are separated by unit kind; no chronological/watch-order or episode-to-chapter mapping is inferred.
- Spoiler-safe rendering hides synopsis/related content until revealed. Separate provider episode/chapter titles, staff and mature labels are unavailable; unit identifiers required for tracking remain visible. Manual content rating is a private user classification, and unknown values are never treated as general content.
- Bulk export, offline sync, tier lists, recommendations, analytics, notification delivery and hosted proof remain later scope. Library selection is 50 displayed titles per page, at most 100 selected per atomic batch. The earlier short-expiry Auth stress limitation remains.

Phase 6C has not been started.
