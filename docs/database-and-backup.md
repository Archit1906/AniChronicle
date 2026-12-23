# Database ERD, migrations and recovery

The [core ER diagram and ownership rules](architecture.md#core-er-diagram) describe 12 domain tables. Four immutable revisions: 0001 core profiles/catalogue baseline, 0002 catalogue, 0003 tracking, 0004 policies (see actual revision filenames for authoritative contents). The migrator owns schemas and domain tables; ani_app is a restricted login with transaction-local identity, forced RLS, scoped owner FKs and append-only progress events. The optional Auth FK is provisioned by the separate documented SQL after Auth schema creation. Alembic checks only the domain schema and preserves that exact external FK. No destructive migration was added.

## Synthetic recovery rehearsal

Use a new Compose project with an unused local port. In backend on PowerShell:
```powershell
$env:ANICHRONICLES_DB_PORT='55436'
docker compose -p anichronicles-phase36-db up -d --wait
# Set APP_ENV=test and the migration, test runtime and admin URLs for this disposable DB.
uv run alembic upgrade 0002_catalogue
uv run alembic upgrade head
uv run alembic check
$env:DEV_FIXTURE_MODE='true'
uv run python scripts/seed_dev.py
docker compose -p anichronicles-phase36-db exec -T db pg_dump -U postgres -Fc -d anichronicles -f /tmp/phase36-synthetic.dump
docker compose -p anichronicles-phase36-db cp db:/tmp/phase36-synthetic.dump ./phase36-synthetic.dump
Get-FileHash phase36-synthetic.dump
docker compose -p anichronicles-phase36-db exec -T db createdb -U postgres -T template0 anichronicles_restore
docker compose -p anichronicles-phase36-db cp ./phase36-synthetic.dump db:/tmp/phase36-restore.dump
docker compose -p anichronicles-phase36-db exec -T db pg_restore -U postgres --exit-on-error --single-transaction -d anichronicles_restore /tmp/phase36-restore.dump
docker compose -p anichronicles-phase36-db exec -T db psql -U postgres -d anichronicles_restore -v ON_ERROR_STOP=1 -c 'GRANT CREATE ON DATABASE anichronicles_restore TO ani_migrator; GRANT CONNECT ON DATABASE anichronicles_restore TO ani_app; REVOKE CREATE ON SCHEMA public FROM PUBLIC;'
# Set AUDIT_SOURCE_DATABASE_URL and AUDIT_RESTORE_DATABASE_URL to the explicit
# postgres URLs at 127.0.0.1:55436/anichronicles and /anichronicles_restore.
uv run python -m scripts.audit_database
```
The same isolated cluster already contains the roles. A fresh cluster requires recreating the restricted roles from reviewed bootstrap SQL with new credentials, before restoration. The script is read-only and restricted to the disposable port/database names. It compares row digests, table ownership/ACL, columns, RLS policies, constraint identities/types and exact non-CHECK definitions, index structure, role properties and Alembic revision. PostgreSQL deparser rewrites CHECK/partial-index expression formatting on restore; use behavioral tests as an additional check. The full 104 tests passed on the restored DB, including denied owner crossings and rollback. Compare before running tests that may create synthetic profiles. Dump SHA-256 was 1f8ab69af915f8433af65e4c0e71d378b226d1898d7b1f3d219ced3956801c42.

For hosted backup, use Supabase-supported logical export with a least-privilege backup operator and controlled encrypted storage, establish owner-approved recovery objectives and retention, separately account for Auth records, keys, object storage and role provisioning. Restore to isolated infrastructure first, run migrations and cross-tenant probes, then obtain owner approval before any production recovery. No live user data or managed Auth backup was handled in this rehearsal.

## Phase 5 additive migration

0005_core_release adds nullable archived_at to library entries and manual_genres (empty array default) to media titles. No previous rows or migrations are removed. The new revision was verified on an isolated upgraded database and an Auth-linked database. Back up the existing database and apply the migration using its configured migration role. Downgrade is intentionally disabled because it would discard Phase 5 metadata and archival state; restore from a verified backup if necessary.

The Phase 5 acceptance audit (contract 1.3.0) makes no schema change. Migration 0005 remains the head. The audit used separate disposable PostgreSQL databases and verified rollback, concurrent revisions, stable IDs and archival restoration.

## Phase 6A additive migration

Revision `0006_advanced_tracking` adds nullable edition and event note/prior-completion link plus a standard-default unit class. The composite event FK is constrained to the same owner/session/unit. Existing rows are preserved and no destructive downgrade is supported. Upgrade a backed-up 0005 database using its migration role, then restart the application. The isolated upgrade and fresh Auth-linked installation passed Alembic model validation.

## Phase 6B additive migration

0007_library_organization creates collections, collection_items, tags, entry_tags, franchises, franchise_titles and release_events. Adds nullable content_rating to titles and an optional private-franchise FK plus revision to relationships. Forced RLS, compound owner references, unique membership and name constraints apply. The grant for organizational deletes is restricted to scoped collections/tags and membership/relationship rows; library and history deletes remain unavailable. Back up the existing database and upgrade using the separate migration role. The upgrade from seeded 0006 and clean Auth-linked schema were verified.
