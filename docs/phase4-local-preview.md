# Open the Phase 4 local preview

Phase 4 provides the approved responsive application shell and frontend interaction previews. Business data is fictional, memory-only and explicitly enabled for local development. Real registration, sign-in, sign-out and profile bootstrap use the existing Supabase Auth integration. Use fictional test email/account details for the disposable proof.

## Windows PowerShell

Open Docker Desktop. The ordinary PostgreSQL instance may keep running on its existing port. The isolated Auth proof uses ports 54321 and 55435; it does not change the ordinary database.

**Terminal 1 — backend and real local Auth**

From the project's backend folder:

```powershell
uv sync --locked --group dev
if (!(Test-Path .env.auth-proof)) { uv run python -m scripts.init_auth_proof }
docker compose --env-file .env.auth-proof -f compose.auth.yaml up -d --wait
$env:MIGRATION_DATABASE_URL="postgresql+psycopg://ani_migrator:local_migration_password@127.0.0.1:55435/anichronicles"
uv run alembic upgrade head
```

On a newly initialized proof database, link the Auth FK once. Check first:

```powershell
$linkExists = docker compose --env-file .env.auth-proof -f compose.auth.yaml exec -T db psql -U postgres -d anichronicles -tAc "SELECT 1 FROM pg_constraint WHERE conname='fk_profiles_auth_user' AND conrelid='ani.profiles'::regclass"
if ($linkExists -ne '1') { Get-Content -Raw sql/link-supabase-profiles.sql | docker compose --env-file .env.auth-proof -f compose.auth.yaml exec -T db psql -U postgres -d anichronicles -v ON_ERROR_STOP=1 }
Remove-Item Env:MIGRATION_DATABASE_URL
$env:APP_ENV="local"
$env:DATABASE_URL="postgresql+psycopg://ani_app:local_app_password@127.0.0.1:55435/anichronicles"
$env:SUPABASE_URL="http://127.0.0.1:54321"
$env:SUPABASE_JWT_ISSUER="http://127.0.0.1:54321/auth/v1"
$env:SUPABASE_JWT_ALLOWED_ALGS="ES256"
$env:METADATA_PROVIDER="none"
uv run python -m scripts.run_api --port 8304
```

**Terminal 2 — frontend**

From the project's frontend folder:

```powershell
pnpm install --frozen-lockfile
$env:APP_ENV="local"
$env:APP_ORIGIN="http://127.0.0.1:3304"
$env:BACKEND_API_BASE_URL="http://127.0.0.1:8304"
$env:NEXT_PUBLIC_SUPABASE_URL="http://127.0.0.1:54321"
$anon=Get-Content ../backend/.env.auth-proof | Where-Object { $_ -like "ANI_AUTH_ANON_KEY=*" }
$env:NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=($anon -split "=",2)[1]
$env:DEV_FIXTURE_MODE="true"
pnpm dev --hostname 127.0.0.1 --port 3304
```

Open [http://127.0.0.1:3304/login](http://127.0.0.1:3304/login), register using a fictional test address and password, then open the dashboard. The development state selector previews Normal, Empty library, Loading and Failed service. Actual account creation and sign-out go through Supabase. Fixture additions, log/correction, rating, status and notes are local to the in-memory workspace. Reload or sign-out discards those changes. Do not use this disposable stack for personal data.

To stop both processes, Ctrl+C in each terminal. From backend, `docker compose --env-file .env.auth-proof -f compose.auth.yaml down` stops the disposable proof. The Auth proof database is temporary, and its generated anon credential expires after a day. For a new expired proof, stop this proof stack, retain the old ignored file for reference or remove it explicitly, then regenerate the disposable configuration. Avoid changing or deleting your ordinary PostgreSQL volume.

## Automated browser acceptance

With both processes running, from frontend set APP_ENV=local, DEV_FIXTURE_MODE=true and ANI_RUN_AUTH_PROOF=true, then run:

```powershell
$env:APP_ENV="local"
$env:DEV_FIXTURE_MODE="true"
$env:ANI_RUN_AUTH_PROOF="true"
node scripts/probe-phase4.mjs
```

The default browser channel is installed Microsoft Edge. Set PLAYWRIGHT_CHANNEL=chrome if installed. ANI_SCREENSHOT_DIR can redirect captures to a scratch directory; default is docs/phase4-screenshots. The proof uses a generated fictional account. Use the standard checks from the frontend README for lock install, lint, type checking, contract drift, unit tests, audit and production build.

For ordinary local foundation use without fixtures, omit DEV_FIXTURE_MODE or set it to false. Production builds reject fixture mode even when APP_ENV=local. Hosted preview/production remain gated.

