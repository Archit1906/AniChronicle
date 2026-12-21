-- Managed / real Supabase Auth database only, AFTER core migrations.
-- Run once as a trusted database administrator who can SET ROLE ani_migrator.
-- Plain PostgreSQL fixture databases intentionally do not have auth.users.
-- Existing profiles must already correspond to Auth subjects; validation fails
-- if any orphan exists. No data is deleted, and deletion remains a later phase.
BEGIN;
GRANT USAGE ON SCHEMA auth TO ani_migrator;
GRANT REFERENCES (id) ON TABLE auth.users TO ani_migrator;
SET LOCAL ROLE ani_migrator;
ALTER TABLE ani.profiles ADD CONSTRAINT fk_profiles_auth_user
    FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE RESTRICT;
REVOKE ALL ON SCHEMA ani, ani_migrations FROM anon, authenticated, service_role;
REVOKE ALL ON ALL TABLES IN SCHEMA ani, ani_migrations FROM anon, authenticated, service_role;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA ani FROM anon, authenticated, service_role;
COMMIT;
