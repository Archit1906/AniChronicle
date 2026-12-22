# Frontend engineering instructions

Follow ../AGENTS.md, ../docs/architecture.md and ../docs/implementation-status.md. Maintain the independent workspace lockfile and CI. Use the same-origin allowlisted gateway, generated contracts and typed client. Never place private credentials in browser code. Keep fixture mode local/test only. Run lint, typecheck, tests, contract checks, audit and production build. The owner explicitly approved Phase 4 visual mockups and implementation on 21 December 2026. Do not start Phase 5 business implementation without explicit owner authorization.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
