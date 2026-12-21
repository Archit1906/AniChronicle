-- Only for the disposable auth-proof PostgreSQL container.
\getenv auth_password ANI_AUTH_DB_PASSWORD
CREATE ROLE supabase_auth_admin LOGIN PASSWORD :'auth_password' NOSUPERUSER NOBYPASSRLS;
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE service_role NOLOGIN;
CREATE SCHEMA auth AUTHORIZATION supabase_auth_admin;
ALTER ROLE supabase_auth_admin SET search_path = auth, public;
GRANT CREATE ON DATABASE anichronicles TO supabase_auth_admin;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
