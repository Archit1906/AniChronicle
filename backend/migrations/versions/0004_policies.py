"""Enforce tenant isolation and core cross-table invariants."""

from alembic import op

revision = "0004_policies"
down_revision = "0003_tracking"
branch_labels = None
depends_on = None

OWNED = [
    "profiles",
    "library_entries",
    "tracking_sessions",
    "sync_operations",
    "progress_events",
    "unit_progress",
]
CATALOGUE = [
    "media_titles",
    "media_units",
    "external_identifiers",
    "genres",
    "media_genres",
    "media_relations",
]


def upgrade():
    op.execute("GRANT USAGE ON SCHEMA ani TO ani_app")
    op.execute("""
    CREATE FUNCTION ani.account_id() RETURNS uuid LANGUAGE sql STABLE
    SET search_path = pg_catalog AS $$
      SELECT NULLIF(current_setting('ani.user_id', true), '')::uuid
    $$
    """)
    op.execute("REVOKE ALL ON FUNCTION ani.account_id() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION ani.account_id() TO ani_app")
    # Fixed, schema-qualified, minimal SECURITY DEFINER function for readiness.
    op.execute("""
    CREATE FUNCTION ani.schema_revision() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = pg_catalog AS $$
      SELECT version_num FROM ani_migrations.alembic_version LIMIT 1
    $$
    """)
    op.execute("REVOKE ALL ON FUNCTION ani.schema_revision() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION ani.schema_revision() TO ani_app")

    for table in OWNED + CATALOGUE:
        op.execute(f"ALTER TABLE ani.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE ani.{table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY migration_owner ON ani.{table} FOR ALL TO ani_migrator USING (true) WITH CHECK (true)"
        )
        op.execute(f"GRANT SELECT ON ani.{table} TO ani_app")
    for table in OWNED:
        op.execute(f"""CREATE POLICY tenant_read ON ani.{table} FOR SELECT TO ani_app
                     USING (user_id = ani.account_id())""")
        op.execute(f"""CREATE POLICY tenant_insert ON ani.{table} FOR INSERT TO ani_app
                     WITH CHECK (user_id = ani.account_id())""")
        op.execute(f"GRANT INSERT ON ani.{table} TO ani_app")
        if table != "progress_events":
            op.execute(f"""CREATE POLICY tenant_update ON ani.{table} FOR UPDATE TO ani_app
                         USING (user_id = ani.account_id()) WITH CHECK (user_id = ani.account_id())""")
            op.execute(f"GRANT UPDATE ON ani.{table} TO ani_app")
    # No runtime DELETE or event UPDATE. Account/entry purge is a future,
    # explicitly scoped maintenance path; append-only audit data stays intact.
    for table in ("media_titles", "media_units", "media_relations"):
        op.execute(f"""CREATE POLICY visible_catalogue ON ani.{table} FOR SELECT TO ani_app
            USING (ani.account_id() IS NOT NULL AND
                   (owner_user_id IS NULL OR owner_user_id=ani.account_id()))""")
        op.execute(f"""CREATE POLICY own_catalogue_insert ON ani.{table} FOR INSERT TO ani_app
            WITH CHECK (owner_user_id=ani.account_id())""")
        op.execute(f"""CREATE POLICY own_catalogue_update ON ani.{table} FOR UPDATE TO ani_app
            USING (owner_user_id=ani.account_id()) WITH CHECK (owner_user_id=ani.account_id())""")
        op.execute(f"GRANT INSERT, UPDATE ON ani.{table} TO ani_app")
    for table in ("external_identifiers", "media_genres"):
        op.execute(f"""CREATE POLICY visible_parent ON ani.{table} FOR SELECT TO ani_app
            USING (EXISTS (SELECT 1 FROM ani.media_titles t WHERE t.id=title_id))""")
    op.execute("""CREATE POLICY authenticated_genres ON ani.genres FOR SELECT TO ani_app
                 USING (ani.account_id() IS NOT NULL)""")

    # Cross-table validation. SECURITY DEFINER is intentional: check canonical
    # identity and visibility across RLS scopes, not just caller-visible rows.
    # It has a fixed search_path and exposes no callable privilege to runtime.
    op.execute("""
    CREATE FUNCTION ani.validate_scope() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
    DECLARE title_owner uuid; title_medium text; other_owner uuid;
    BEGIN
      IF TG_TABLE_NAME='media_titles' THEN
        IF TG_OP='UPDATE' AND (NEW.id IS DISTINCT FROM OLD.id OR
           NEW.owner_user_id IS DISTINCT FROM OLD.owner_user_id OR
           NEW.medium IS DISTINCT FROM OLD.medium) THEN
          RAISE EXCEPTION 'Title identity and ownership are immutable' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='media_units' THEN
        SELECT owner_user_id, medium INTO title_owner, title_medium
          FROM ani.media_titles WHERE id=NEW.title_id;
        IF NOT FOUND OR (title_owner IS NOT NULL AND
             NEW.owner_user_id IS DISTINCT FROM title_owner) OR
           (title_medium='anime' AND NEW.unit_kind<>'episode') OR
           (title_medium='reading' AND NEW.unit_kind='episode') THEN
          RAISE EXCEPTION 'Invalid unit scope or kind' USING ERRCODE='23514';
        END IF;
        IF TG_OP='UPDATE' AND (NEW.title_id IS DISTINCT FROM OLD.title_id OR
            NEW.owner_user_id IS DISTINCT FROM OLD.owner_user_id OR
            NEW.unit_kind IS DISTINCT FROM OLD.unit_kind OR
            NEW.unit_key IS DISTINCT FROM OLD.unit_key OR NEW.id IS DISTINCT FROM OLD.id) THEN
          RAISE EXCEPTION 'Unit identity is immutable' USING ERRCODE='23514';
        END IF;
        PERFORM pg_advisory_xact_lock(hashtextextended(
           NEW.title_id::text || ':' || NEW.unit_kind || ':' || NEW.unit_key, 0));
        IF EXISTS (SELECT 1 FROM ani.media_units u WHERE u.title_id=NEW.title_id
           AND u.unit_kind=NEW.unit_kind AND u.unit_key=NEW.unit_key AND u.id<>NEW.id
           AND (u.owner_user_id IS NULL OR NEW.owner_user_id IS NULL)) THEN
          RAISE EXCEPTION 'Unit identity collides with canonical or private unit' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='external_identifiers' THEN
        SELECT owner_user_id INTO title_owner FROM ani.media_titles WHERE id=NEW.title_id;
        IF NOT FOUND OR title_owner IS NOT NULL THEN
          RAISE EXCEPTION 'External identity requires shared title' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='media_relations' THEN
        SELECT owner_user_id INTO title_owner FROM ani.media_titles WHERE id=NEW.from_title_id;
        IF NOT FOUND OR (title_owner IS NOT NULL AND title_owner IS DISTINCT FROM NEW.owner_user_id) THEN
          RAISE EXCEPTION 'Invalid relationship scope' USING ERRCODE='23514';
        END IF;
        SELECT owner_user_id INTO other_owner FROM ani.media_titles WHERE id=NEW.to_title_id;
        IF NOT FOUND OR (other_owner IS NOT NULL AND other_owner IS DISTINCT FROM NEW.owner_user_id) THEN
          RAISE EXCEPTION 'Invalid relationship scope' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='library_entries' THEN
        SELECT owner_user_id INTO title_owner FROM ani.media_titles WHERE id=NEW.title_id;
        IF NOT FOUND OR (title_owner IS NOT NULL AND title_owner<>NEW.user_id) THEN
          RAISE EXCEPTION 'Title not visible to account' USING ERRCODE='23514';
        END IF;
        IF TG_OP='UPDATE' AND (NEW.title_id IS DISTINCT FROM OLD.title_id OR
            NEW.user_id IS DISTINCT FROM OLD.user_id OR NEW.id IS DISTINCT FROM OLD.id) THEN
          RAISE EXCEPTION 'Entry identity is immutable' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='tracking_sessions' THEN
        IF NEW.resume_unit_id IS NOT NULL THEN
          SELECT owner_user_id INTO other_owner FROM ani.media_units
            WHERE id=NEW.resume_unit_id AND title_id=NEW.title_id;
          IF NOT FOUND OR (other_owner IS NOT NULL AND other_owner<>NEW.user_id) THEN
            RAISE EXCEPTION 'Resume unit not visible' USING ERRCODE='23514';
          END IF;
        END IF;
        IF TG_OP='UPDATE' AND (NEW.user_id IS DISTINCT FROM OLD.user_id OR
            NEW.entry_id IS DISTINCT FROM OLD.entry_id OR NEW.title_id IS DISTINCT FROM OLD.title_id OR
            NEW.id IS DISTINCT FROM OLD.id OR NEW.session_number IS DISTINCT FROM OLD.session_number) THEN
          RAISE EXCEPTION 'Session identity is immutable' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME IN ('progress_events','unit_progress') THEN
        SELECT owner_user_id INTO other_owner FROM ani.media_units
          WHERE id=NEW.unit_id AND title_id=NEW.title_id;
        IF NOT FOUND OR (other_owner IS NOT NULL AND other_owner<>NEW.user_id) THEN
          RAISE EXCEPTION 'Unit not visible to account' USING ERRCODE='23514';
        END IF;
        IF TG_TABLE_NAME='unit_progress' THEN
          IF NOT EXISTS (SELECT 1 FROM ani.progress_events e
             WHERE e.id=NEW.latest_event_id AND e.to_state=NEW.state
               AND e.user_id=NEW.user_id AND e.session_id=NEW.session_id AND e.unit_id=NEW.unit_id) THEN
            RAISE EXCEPTION 'Projection must match effective event' USING ERRCODE='23514';
          END IF;
          IF NEW.completion_event_id IS NOT NULL AND NOT EXISTS (
             SELECT 1 FROM ani.progress_events e WHERE e.id=NEW.completion_event_id
             AND e.to_state='completed' AND e.user_id=NEW.user_id
             AND e.session_id=NEW.session_id AND e.unit_id=NEW.unit_id) THEN
            RAISE EXCEPTION 'Completion event is invalid' USING ERRCODE='23514';
          END IF;
        END IF;
      END IF;
      RETURN NEW;
    END $$
    """)
    op.execute("REVOKE ALL ON FUNCTION ani.validate_scope() FROM PUBLIC")
    for table in (
        "media_titles",
        "media_units",
        "external_identifiers",
        "media_relations",
        "library_entries",
        "tracking_sessions",
        "progress_events",
        "unit_progress",
    ):
        op.execute(f"""CREATE TRIGGER enforce_scope BEFORE INSERT OR UPDATE ON ani.{table}
                     FOR EACH ROW EXECUTE FUNCTION ani.validate_scope()""")
    # Explicit deny for shared Data API roles if Supabase roles are present.
    op.execute("""
    DO $$ DECLARE role_name text; BEGIN
      FOREACH role_name IN ARRAY ARRAY['anon','authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=role_name) THEN
          EXECUTE format('REVOKE ALL ON SCHEMA ani FROM %I',role_name);
          EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA ani FROM %I',role_name);
        END IF;
      END LOOP;
    END $$
    """)


def downgrade():
    raise RuntimeError("Destructive downgrade disabled; use a tested backup/restore")
