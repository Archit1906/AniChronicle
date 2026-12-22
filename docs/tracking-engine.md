# Core tracking engine

Phase 5 uses owner-scoped tracking sessions, stable title and unit UUIDs, append-only progress events, effective per-session unit projections and operation receipts. The server derives the database subject from verified Supabase Auth. Every state-changing command completes within the owner transaction.

A known manual total produces numbered unit rows. Unknown totals permit explicit labels, including chapter zero and fractional labels without guessing the next label. Ordered range commands use stored ordering, while a single nonsequential log leaves earlier gaps intact. Volume counters are separate. Extra units remain separately counted. Known-total completion is suggested, and explicit completion closes a pass. A repeat starts another pass and retains historical sessions.

A command contains a unique operation ID and, when updating an existing resource, the revision it was based on. The owner row lock serializes writes. The receipt fingerprint includes route identity and canonical command payload. An exact replay returns the recorded result, changed payload is a conflict, and stale revision requires review. Progress events and projections are atomic. Correcting or undoing adds compensating events with links to the previous effective event. Missing historical dates retain unknown precision.

See the [Phase 5 report](phase5-report.md) and actual OpenAPI contract.
