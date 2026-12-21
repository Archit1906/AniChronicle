# Frontend workspace

Node 24 and pnpm 11.25.0; use the committed lockfile. Copy .env.example to
.env.local and run `pnpm install --frozen-lockfile`, then `pnpm dev`. Set
BACKEND_API_BASE_URL to the fixed local FastAPI origin. No client-side domain
token or provider key exists. Only the foundation status route is implemented.
The web server fetches live backend version/readiness with timeout and no
cache; no fake catalogue or login is shown. Midnight Violet base tokens are
included; the main design system/pages are reserved for Phase 4.

Checks: `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`.
