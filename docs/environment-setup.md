# Reproducible local setup

Use branch `phase-3.6-readiness` in the existing repository. Frontend and backend maintain independent runtimes, lockfiles and CI, per ADR-001. Install Git, Docker Desktop (PostgreSQL 16), Python 3.12.16, uv 0.13.16, Node 24.14.0 and pnpm 11.25.0. The runtime files pin the audited versions. Install without modifying locks.

From backend:
```powershell
uv sync --locked --group dev
uv pip check
Copy-Item .env.example .env # only on a fresh checkout
docker compose up -d --wait
uv run alembic upgrade head
uv run python -m scripts.run_api --port 8000
```
The example credentials are synthetic and local-only. Use an unused host port via `ANICHRONICLES_DB_PORT` when needed. The container port stays 5432. Match the runtime and migrator URLs to the chosen host port. Never replace a populated volume to resolve a connection error. Use migration credentials exclusively for migrations, and ani_app for the running service.

From frontend:
```powershell
pnpm install --frozen-lockfile
Copy-Item .env.example .env.local # only on a fresh checkout
pnpm build
pnpm start --hostname 127.0.0.1 --port 3000
```
Check /health/live, /health/ready, /v1/version and /v1/capabilities at port 8000. The default provider is none; fixture mode and Auth default off. See [security](security.md) for the isolated local Supabase Auth setup and required environment settings. Set APP_ORIGIN and BACKEND_API_BASE_URL to exact local origins and never place backend DB credentials or service-role Auth secrets in frontend variables. Keep environment files and generated proof secrets ignored. Public publishable Auth key is the only client Auth credential.

For Linux/macOS replace Copy-Item with cp and PowerShell environment assignments with export. See [verification](verification-report.md) for the exact isolated audit configuration, [database recovery](database-and-backup.md) and [hosting gates](deployment-readiness.md).
