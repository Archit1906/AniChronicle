# Phase 6A - Advanced tracking acceptance report

## Scope

**Local Phase 6A acceptance verified.** Hosted and provider gates remain independent.

The original Master Project Specification, UI/UX specification and Phase 3 engineering specification were reviewed for tracking, identity, dates, event history, ownership and migration requirements. The verified Phase 5 baseline was used as the starting point. Midnight Violet light/dark design, account boundaries and existing tracking routes are retained. Kitsu remains PENDING and disabled, MyAnimeList remains disabled, and no other provider or paid dependency was added.

## Implementation

| Requested step | Delivered behavior |
|---|---|
| Advanced units | Private unit creation, immutable UUID and kind/key identity, explicit integer order, display-label/order correction, chapter zero, fractional labels, prologues, specials, bonus units, OVAs and edition-specific extras. Known canonical totals remain protected. |
| Checklist | Per-unit completed/skipped/unlogged state, extra and edition labels, known or explicitly unknown completion date, personal note, selection, 25-unit pages, label search, resume jump and individual log/correct/edit controls. |
| Independent volumes | Volume checklist and progress summary per title and session. No automatic chapter completion or combined percentage. |
| Rewatch/reread | Explicit completion and new-pass workflows, pass selection, previous-session progress and dates, independent summaries, open-session uniqueness, and historical logging with explicit confirmation. |
| Historical logging | Exact timestamp with offset, calendar date, unknown date and optional private note. Database retains actual recording instant. Timeline uses account time zone for instant dates. |
| Batch operations | Complete selected, skip selected, clear selected, mark through, explicit complete/clear range. Range preview and confirmation; maximum 100 affected units in an atomic progress command. |
| Corrections | Append-only same-state date/note correction, exact prior-completion linkage, eligible individual undo and all-or-nothing operation reversal. |
| Timeline | Authenticated activity query with media, title, action, session, account-local date range and unknown-date filters, keyset pagination, grouped date display, effective/historical labels and correction/reversal controls. |
| Frontend | Existing title progress and history surfaces extended, plus the persistent Activity page. Same-origin gateway and API capability boundary retained. |

## Migration and integrity

Migration `0006_advanced_tracking` adds nullable edition, private event note and prior-completion-event reference, plus a standard-default unit classification. Existing rows, UUIDs, event ledger, migrations 0001–0005, compound owner references, RLS and append-only grants are preserved. The new composite foreign key enforces the previous-completion reference within the same account, session and unit. Unit edits affect only owner-private units; new private extras for shared titles do not modify shared catalogue rows.

The migration was tested on a Phase 5 database containing original synthetic fixtures, and on a fresh Auth-linked database. Alembic's model check passed. Operation IDs, owner-row serialization, revision checks and transaction receipts are reused. Batch validation/selection and event/projection updates are one transaction: an invalid reference or stale event causes rollback of the whole operation. Duplicate completion is a no-op. A range preview is advisory until the same session revision is supplied when committing; a changed session requires review.

## API contract

Backend 0.3.0 and API contract 1.4.0. OpenAPI and generated TypeScript are pinned to `api-contract-v1.4.0`.

| Method | Operational route | Change |
|---|---|---|
| POST | /v1/catalog/titles/{title_id}/units | Private unit creation; expected revision is the library entry revision |
| PATCH | /v1/catalog/titles/{title_id}/units/{unit_id} | Private unit display/order/class correction; expected revision is the unit revision |
| POST | /v1/sessions/{session_id}/progress/preview | Revision-checked complete or clear range preview |
| POST | /v1/sessions/{session_id}/progress | New batch, historical, date-correction and operation-reversal actions |
| GET | /v1/sessions/{session_id}/progress | Unit descriptors, effective completion date/note, session volume summary |
| GET | /v1/library/{entry_id}/sessions | Session dates and independent volume summary |
| GET | /v1/activity | Stable recording-time/UUID keyset cursor, local calendar date, action/title/session/medium filters and effective event metadata |
| GET | /v1/dashboard | Historical distinct completed titles alongside existing current-status counts and completed sessions |

The existing explicit session-completion and first/repeat start routes remain operational. Other draft routes are excluded from the gateway.

## Requirements traceability

| Requirement | Verification |
|---|---|
| TRK-07 | Interactive checklist, timestamps, skips, notes and correction operations |
| TRK-08 | Stable private identities, explicit order, chapter zero, fraction, OVA and editions |
| TRK-09 | Separate volume tracking and independent unknown totals |
| TRK-10 | Exact, date-only and unknown historical occurrence time with separate recording instant |
| TRK-11, LIB-07 | Separate complete and repeat sessions, old history retained and only one open pass |
| TRK-12 | Atomic batch commands, range preview, revision-checked reversal and calendar-date timeline |
| DSH-04 | Account-scoped filtered, paginated history, date correction and undo |

## Modified areas

- Backend migration and model, private unit service, tracking and shared read models, core router, contract inventory and version, readiness and database audit.
- Frontend advanced tracker, timeline, title details, dashboard and workspace state, typed API client, gateway, generated contracts and responsive styles.
- Real PostgreSQL tests, gateway allowlist test, real Auth browser acceptance, screenshots and implementation documentation.

The verified Phase 5 baseline is commit `bfd6ed199e0ce38c2d69230783a1535da7165319`. The immutable Phase 6A commit is identified by branch `phase-5-core-backend` and release contract tag `api-contract-v1.4.0`; the hash is available from Git history. Repository layout is retained.

## Verification

- Phase 5 baseline before changes: 141 backend tests, 22 frontend tests.
- Four new PostgreSQL acceptance tests exercise private editions, chapter zero and fractional labels, independent volumes, historical notes/dates and timezone boundary, repeat sessions, explicit ranges, preview, skipped states, stale operation undo, rollback, keyset paging and account denial.
- Previously passing Phase 5 production-build browser test rerun on Phase 6A with genuine local Auth and fixture mode disabled: passed.
- Final backend suite: **145 passed**, zero failures or skips. Ruff lint/format, mypy, OpenAPI pin and Alembic model check passed.
- Final frontend suite: **23 passed**, zero failures or skips. ESLint, TypeScript, generated contract checks and production build passed.
- Real Auth browser Phase 6A: passed on the production build. Created private OVA, chapter zero, fractional and edition-specific units; selected and skipped units; exercised exact and date-only records with notes; reviewed and committed explicit ranges and corrections; paged and jumped to resume; created and retained repeat passes; logged independent volume progress; filtered the timeline and superseded a historical date. The final 390px checklist showed persisted updates without horizontal overflow.
- Initially, two browser assertions matched ambiguous labels; the filter gained explicit accessible labels and the correction proof selected the exact date field. The complete rerun passed.

Screenshots from the final real Auth proof contain only synthetic titles and notes.

- [Anime checklist and OVA](phase6a-screenshots/anime-checklist.png)
- [Separate session history](phase6a-screenshots/session-history.png)
- [Fractional and edition-specific checklist](phase6a-screenshots/fractional-edition-checklist.png)
- [Independent volume checklist](phase6a-screenshots/independent-volume-checklist.png)
- [Filtered activity timeline and date correction](phase6a-screenshots/filtered-activity-timeline.png)
- [Mobile checklist](phase6a-screenshots/mobile-checklist.png)

## Limitations and boundaries

- Private unit metadata edits are owner-scoped; shared provider metadata stays protected. Edition-specific private units count as extras so they cannot inflate canonical percentages. Correct a declared manual total before logging new out-of-range canonical units.
- Current workspace loads bounded account data and presents 25-unit checklist pages. Timeline requests server-side pages of 25 with stable keyset cursors. Grouping covers loaded history, with additional pages available.
- Exact historical timestamp input requires an explicit offset. Calendar-only and unknown dates preserve precision. Hosted deployment, physical-device/network proof and the earlier short-expiry Auth stress limitation remain separate.
- No verified chapter-to-volume map is available. External metadata and artwork remain permission-gated. Advanced historical analytics, offline queue, collections, scheduling and later modules are outside Phase 6A.

Phase 6B has not been started.
