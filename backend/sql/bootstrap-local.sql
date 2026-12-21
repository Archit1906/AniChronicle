-- Local disposable development database only. Never run with these passwords
-- on a hosted or shared database. Run as the local bootstrap administrator.
CREATE ROLE ani_migrator LOGIN PASSWORD 'local_migration_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE ani_app LOGIN PASSWORD 'local_app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT CREATE ON DATABASE anichronicles TO ani_migrator;
GRANT CONNECT ON DATABASE anichronicles TO ani_app;
-- Alembic's private version table lives in a separate migration schema.
CREATE SCHEMA ani_migrations AUTHORIZATION ani_migrator;
REVOKE ALL ON SCHEMA ani_migrations FROM PUBLIC;
