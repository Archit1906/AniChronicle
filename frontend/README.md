# Frontend workspace

Node 24 and pnpm 11.25.0; use the committed lockfile. Copy .env.example to
.env.local and run `pnpm install --frozen-lockfile`, then `pnpm dev`. Set
BACKEND_API_BASE_URL to the fixed local FastAPI origin. No client-side domain
token or metadata provider key exists. The status route and local authentication
foundation are implemented.
The web server fetches live backend version/readiness with timeout and no
cache; no fake catalogue or login is shown. Midnight Violet base tokens are
included; the main design system/pages are reserved for Phase 4.

Set the Auth values in `.env.local`, or use the isolated proof setup in
[docs/security.md](../docs/security.md). `/login` provides password registration
and login, `/auth/callback` handles the PKCE code, `/account` verifies identity
server-side and calls the same-origin profile gateway. Auth sessions use the
official Supabase SSR package with server-only cookie handling. Sign-out clears
the local session and navigates away from the private page. No user account or
provider credentials are required for the default foundation build.

Checks: `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`.
