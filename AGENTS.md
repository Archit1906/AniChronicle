# AniChronicles engineering instructions
Read docs/architecture.md and docs/implementation-status.md before changing code.
Work phase by phase. Keep frontend/ and backend/ independently installable; do
not add paid services, unapproved metadata providers, scraped records, or real
personal data to this public repository. Do not enable fixtures in preview or
production. Never commit keys or personal data. FastAPI is the sole future
domain API; require verified identity before using the scoped DB transaction
helper. Use PostgreSQL and migrations; preserve existing history and enforce
account isolation. Do not represent unfinished features as working.
Run backend and frontend checks appropriate to the changes and update status
with actual evidence, including failed or skipped tests. Keep approved UI/UX
(Midnight Violet, light/dark, top nav) for Phase 4. No feature phase ahead of scope.
