# Core tracking engine

Phase 5 uses owner-scoped tracking sessions, stable title and unit UUIDs, append-only progress events, effective per-session unit projections and operation receipts. The server derives the database subject from verified Supabase Auth. Every state-changing command completes within the owner transaction.

A known manual total produces numbered unit rows. Unknown totals permit explicit labels, including chapter zero and fractional labels without guessing the next label. Ordered range commands use stored ordering, while a single nonsequential log leaves earlier gaps intact. Volume counters are separate. Extra units remain separately counted. Known-total completion is suggested, and explicit completion closes a pass. A repeat starts another pass and retains historical sessions.

A command contains a unique operation ID and, when updating an existing resource, the revision it was based on. The owner row lock serializes writes. The receipt fingerprint includes route identity and canonical command payload. An exact replay returns the recorded result, changed payload is a conflict, and stale revision requires review. Progress events and projections are atomic. Correcting or undoing adds compensating events with links to the previous effective event. Missing historical dates retain unknown precision.

See the [Phase 5 report](phase5-report.md) and actual OpenAPI contract.

## Phase 5 acceptance refinements

Numeric manual unit labels compare by their canonical decimal value, so equivalent forms reuse one identity. Existing ambiguous legacy labels require explicit review. When totals are revised, previously logged out-of-range units and historical events remain intact. A mismatched materialized total suppresses the percentage, and resume uses eligible in-range units. Explicit extras and volumes retain separate counters. Range logging permits up to 100 newly changed units per command, including ranges that cross already-completed units.

Undo eligibility is calculated per unit from its effective projection; repeated corrections restore the underlying original completion event and precision. Completed session counts include archived history, whereas title counts reflect the active library. The browser can retry the same operation ID after lost responses and re-fetch authoritative state on conflict.

## Advanced tracking (Phase 6A)

Private unit edit leaves UUID, unit kind, key and edition identity intact. Explicit integer ordering persists; the owner's entry and session revisions advance on changes. Historical logging to closed sessions is explicit, retaining closed status. Confirmed selections, range completion/clear and skips make up to 100 changes per command. The server re-evaluates range selection and requires the previewed session revision. All events and projections commit or roll back together.

Date edits supersede the current completion with an append-only same-state correction, retaining its earlier completion pointer and note. Reversal restores that pointer, and an operation reversal is rejected atomically if any event is stale. Timeline uses local dates for timestamped events and the original date for date-only events.
