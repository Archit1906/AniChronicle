# Phase 5 completion audit - core manual tracking

## Scope and acceptance

**Local Phase 5 core manual-tracking acceptance: verified.** Provider approval and hosted release remain pending.

This audit verifies the authenticated manual-tracking release independently of external catalogue approval. AniChronicles continues to use one repository with separate frontend and backend workspaces. Backend 0.2.2 and API contract 1.3.0 are paired; schema revision 0005 remains the head. Live Kitsu is disabled with permission PENDING, and the existing offline adapter and synthetic tests remain supported. No live provider requests or new provider records were used.

| Phase | Acceptance criteria | Evidence |
|---|---|---|
| 5.1 | Registration, login, account bootstrap and preferences | Local Supabase Auth, owner profile, revision-aware preferences and database tests |
| 5.2 | Private manual catalogue with anime, manga, manhwa, manhua and unclassified titles, optional totals and metadata | PostgreSQL acceptance tests for all five classifications, distinct identities, filtering and title-only creation |
| 5.3 | Persistent library, statuses, ratings, favorites, notes, dates, archival and restoration | PostgreSQL tests for duplicate addition, exact ratings, filtered/paged queries, archive/restore preserving UUID, and private fields |
| 5.4 | Explicit session creation, completion, repeat and retained history | PostgreSQL tests for pass transitions, explicit completion, separate history and count definitions |
| 5.5 | Episode, chapter and volume logging, gaps, extras, known/unknown totals | Regression tests for fractional labels, numeric deduplication, nonsequential progress, edited totals, ranges and independent volumes |
| 5.6 | Correction and undo retaining the ledger and date precision | Repeated correction regression restores original completion event; activity exposes per-unit undo eligibility |
| 5.7 | Dashboard status counts, continue list and recent activity | Real dashboard query and regression for completed titles versus completed sessions, including preserved archived history |
| 5.8 | Connected workspace, pending state, retry, optimistic personal fields and conflict review | Production build, frontend suite and local browser proof; server reconciliation and rollback of pending personal edits |
| 5.9 | Durable transactions, replay, account isolation and multi-client persistence | PostgreSQL concurrency tests, atomic rollback, unique operation receipts, RLS and local browser proof |
| 5.10 | Regression suite and documentation | Test evidence and outstanding release gates below |

## Corrections made during the audit

- Equivalent numeric labels reuse a single unit identity. Existing ambiguous records require review. Revised totals preserve historical units, prevent incorrect percentages and constrain resume to eligible units.
- Known and unknown progress, extra units and independent volume totals are handled separately. Range operations cap newly changed units at 100 without requiring prior completed units to be logged again.
- Explicit session completion handles abandoned sessions. Undo availability is computed from current per-unit projections. Repeated correction preserves the original completion time and precision.
- The dashboard distinguishes completed library titles from historical completed sessions. It uses database-derived continue and recent activity data.
- Manual title creation supports catalogue-only use, and the original form retains its operation ID for uncertain-response retry. Personal field edits have optimistic display with rollback and authoritative refresh. Pending confirms and revision conflicts are surfaced to the user.
- Profile preferences, title and library metadata, notes, ratings and preferences remain stored against the signed-in account. All corrections preserve existing identities.

## Automated verification

| Check | Result |
|---|---|
| Backend regression against isolated migrated PostgreSQL | 141 passed, zero failed or skipped |
| New PostgreSQL acceptance regressions | 5 passed (included above) |
| Backend Ruff, formatting, mypy and generated artifacts | Passed |
| Alembic upgrade and model check, synthetic seed | Passed |
| Frontend ESLint, TypeScript, pinned contracts and production build | Passed |
| Frontend unit/integration tests | 22 passed, zero failed or skipped |
| Kitsu synthetic regression and disabled-provider behavior | Included in the passing suites |
| Real Auth and production-build browser acceptance | Passed |
| Tracked-file and historical secret scan | 0 findings |
| User database and configuration | No migration or modification required for this audit |

The isolated database uses the restricted runtime role. The five added acceptance tests verify catalogue/library/profile/dashboard queries, total changes and numeric labels, transaction rollback and concurrent stale revisions, repeated correction, and long known ranges. The full suite also runs the prior authentication, provider, security and tracking regressions. The existing Starlette/httpx TestClient deprecation warning does not fail the tests. On Windows the PostgreSQL suite uses the selector event loop.

## Browser acceptance

The opt-in production-build browser script uses local Supabase Auth and a separate migrated PostgreSQL database with synthetic accounts. The normal application runtime uses fixture mode disabled and external metadata disabled. The completed run passed against real local Auth with standard one-hour access tokens.

- Registered a new account and verified its genuine empty dashboard.
- Forced a lost response after a committed manual-title request, retried the original form and verified the same operation ID and a single saved title.
- Logged nonsequential episodes, an extra, a correction and an ordered range, explicitly completed the pass, saved rating/dates/notes and began a new pass.
- Created a catalogue-only manga and added it to the library, logged known chapters, and logged a fractional unknown-total chapter with an independent volume.
- Saved preferences and verified their persistence and theme after reload.
- Signed in from an independent mobile-sized browser, changed a rating, verified a stale edit in the first browser produced an explicit conflict and refreshed values, then observed progress saved by the second browser after reloading the first.
- Signed out, signed in again, and verified the stored personal notes and rating. Registered another account and received 404 for the first account's title, entry, progress read and progress write. Confirmed automatic discovery remained unavailable.

Screenshots from the completed run contain only synthetic account and title data.

- [Empty dashboard](phase5-acceptance-screenshots/empty-dashboard.png)
- [Known episode progress](phase5-acceptance-screenshots/completed-progress.png)
- [Separate passes and history](phase5-acceptance-screenshots/separate-passes.png)
- [Fractional reading progress](phase5-acceptance-screenshots/fractional-reading.png)
- [Saved preferences](phase5-acceptance-screenshots/persisted-preferences.png)
- [Independent mobile browser](phase5-acceptance-screenshots/independent-mobile.png)
- [Persisted dashboard](phase5-acceptance-screenshots/dashboard.png)

A prior attempt using the Auth proof environment's deliberately short 60-second token lifetime encountered an unauthenticated response in the long-running browser flow. A disposable Compose override set the acceptance-run lifetime to 3,600 seconds. Long-running expiry/refresh under concurrent browser requests needs additional verification; the committed Auth configuration is retained.

## Outstanding work and provider gates

- Kitsu permissions for independent display, normalized storage/caching and artwork reuse are PENDING. Live endpoint behavior, live metadata coverage and actual import remain unverified. See [Phase 5.2.1](phase5.2.1-kitsu-report.md) and the [provider register](providers/decision-register.md).
- MyAnimeList remains disabled. Automatic external discovery, cover artwork and provider refresh depend on approved capabilities. Manual catalogue search, cover placeholders and personal tracking work independently.
- Hosted deployment, email delivery/recovery on a hosted Auth project and actual physical device/network verification remain separate acceptance gates. Local independent browser contexts exercise server-backed persistence under the same account.
- The manual known-total bound is 2,000 units, range commands change at most 100 units, and account workspace retrieval has bounded pagination. Larger-library optimization, offline queue/reconnect, translation, comprehensive spoiler filtering and advanced analytics remain later scope.
- Phase 6 has not been started. It requires verified Phase 5 core acceptance and separate owner authorization.

Previous reports preserve the historical [first manual release](phase5-report.md) and [Kitsu offline implementation](phase5.2.1-kitsu-report.md).
