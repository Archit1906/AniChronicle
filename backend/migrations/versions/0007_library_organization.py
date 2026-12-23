"""Private library organization, franchises and manual release schedules."""

import sqlalchemy as sa
from alembic import op

revision = "0007_library_organization"
down_revision = "0006_advanced_tracking"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "CREATE TABLE ani.collections (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tuser_id UUID NOT NULL, \n\tname VARCHAR(100) NOT NULL, \n\tnormalized_name VARCHAR(400) NOT NULL, \n\tdescription TEXT, \n\trevision BIGINT DEFAULT 1 NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_collections PRIMARY KEY (id), \n\tCONSTRAINT uq_collection_owner UNIQUE (user_id, id), \n\tCONSTRAINT uq_collection_name UNIQUE (user_id, normalized_name), \n\tCONSTRAINT ck_collections_revision CHECK (revision > 0), \n\tCONSTRAINT fk_collections_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute(
        "CREATE TABLE ani.collection_items (\n\tuser_id UUID NOT NULL, \n\tcollection_id UUID NOT NULL, \n\tentry_id UUID NOT NULL, \n\tCONSTRAINT pk_collection_items PRIMARY KEY (collection_id, entry_id), \n\tCONSTRAINT fk_collection_item_owner FOREIGN KEY(user_id, collection_id) REFERENCES ani.collections (user_id, id) ON DELETE CASCADE, \n\tCONSTRAINT fk_collection_item_entry FOREIGN KEY(user_id, entry_id) REFERENCES ani.library_entries (user_id, id), \n\tCONSTRAINT fk_collection_items_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute(
        "CREATE TABLE ani.tags (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tuser_id UUID NOT NULL, \n\tname VARCHAR(100) NOT NULL, \n\tnormalized_name VARCHAR(400) NOT NULL, \n\trevision BIGINT DEFAULT 1 NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_tags PRIMARY KEY (id), \n\tCONSTRAINT uq_tag_owner UNIQUE (user_id, id), \n\tCONSTRAINT uq_tag_name UNIQUE (user_id, normalized_name), \n\tCONSTRAINT ck_tags_revision CHECK (revision > 0), \n\tCONSTRAINT fk_tags_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute(
        "CREATE TABLE ani.entry_tags (\n\tuser_id UUID NOT NULL, \n\tentry_id UUID NOT NULL, \n\ttag_id UUID NOT NULL, \n\tCONSTRAINT pk_entry_tags PRIMARY KEY (entry_id, tag_id), \n\tCONSTRAINT fk_entry_tag_entry FOREIGN KEY(user_id, entry_id) REFERENCES ani.library_entries (user_id, id), \n\tCONSTRAINT fk_entry_tag_owner FOREIGN KEY(user_id, tag_id) REFERENCES ani.tags (user_id, id) ON DELETE CASCADE, \n\tCONSTRAINT fk_entry_tags_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute(
        "CREATE TABLE ani.franchises (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tuser_id UUID NOT NULL, \n\tname VARCHAR(100) NOT NULL, \n\tnormalized_name VARCHAR(400) NOT NULL, \n\trevision BIGINT DEFAULT 1 NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_franchises PRIMARY KEY (id), \n\tCONSTRAINT uq_franchise_owner UNIQUE (user_id, id), \n\tCONSTRAINT uq_franchise_name UNIQUE (user_id, normalized_name), \n\tCONSTRAINT ck_franchises_revision CHECK (revision > 0), \n\tCONSTRAINT fk_franchises_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute(
        "CREATE TABLE ani.franchise_titles (\n\tuser_id UUID NOT NULL, \n\tfranchise_id UUID NOT NULL, \n\ttitle_id UUID NOT NULL, \n\tCONSTRAINT pk_franchise_titles PRIMARY KEY (franchise_id, title_id), \n\tCONSTRAINT fk_franchise_title_owner FOREIGN KEY(user_id, franchise_id) REFERENCES ani.franchises (user_id, id) ON DELETE CASCADE, \n\tCONSTRAINT fk_franchise_titles_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id), \n\tCONSTRAINT fk_franchise_titles_title_id_media_titles FOREIGN KEY(title_id) REFERENCES ani.media_titles (id)\n)"
    )
    op.execute(
        "CREATE TABLE ani.release_events (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tuser_id UUID NOT NULL, \n\ttitle_id UUID NOT NULL, \n\tunit_label VARCHAR(100), \n\tscheduled_at TIMESTAMP WITH TIME ZONE, \n\tscheduled_on DATE, \n\tcertainty VARCHAR(12) NOT NULL, \n\trelease_state VARCHAR(12) NOT NULL, \n\tprevious_at TIMESTAMP WITH TIME ZONE, \n\tprevious_on DATE, \n\trevision BIGINT DEFAULT 1 NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_release_events PRIMARY KEY (id), \n\tCONSTRAINT ck_release_events_certainty CHECK (certainty IN ('confirmed','tentative','unknown')), \n\tCONSTRAINT ck_release_events_state CHECK (release_state IN ('scheduled','cancelled','rescheduled')), \n\tCONSTRAINT ck_release_events_schedule_precision CHECK ((certainty='unknown' AND scheduled_at IS NULL AND scheduled_on IS NULL) OR (certainty IN ('confirmed','tentative') AND ((scheduled_at IS NOT NULL) <> (scheduled_on IS NOT NULL)))), \n\tCONSTRAINT ck_release_events_previous_precision CHECK (previous_at IS NULL OR previous_on IS NULL), \n\tCONSTRAINT ck_release_events_revision CHECK (revision > 0), \n\tCONSTRAINT fk_release_events_user_id_profiles FOREIGN KEY(user_id) REFERENCES ani.profiles (user_id), \n\tCONSTRAINT fk_release_events_title_id_media_titles FOREIGN KEY(title_id) REFERENCES ani.media_titles (id)\n)"
    )
    op.execute(
        "CREATE INDEX ix_release_owner_date ON ani.release_events (user_id, scheduled_on, scheduled_at)"
    )

    op.add_column("media_titles", sa.Column("content_rating", sa.String(12)), schema="ani")
    op.create_check_constraint(
        "ck_media_titles_content_rating",
        "media_titles",
        "content_rating IN ('general','mature')",
        schema="ani",
    )
    op.add_column("media_relations", sa.Column("franchise_id", sa.Uuid()), schema="ani")
    op.add_column(
        "media_relations",
        sa.Column("revision", sa.BigInteger(), nullable=False, server_default=sa.text("1")),
        schema="ani",
    )
    op.create_foreign_key(
        "fk_relation_franchise",
        "media_relations",
        "franchises",
        ["owner_user_id", "franchise_id"],
        ["user_id", "id"],
        source_schema="ani",
        referent_schema="ani",
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_relation_from_member",
        "media_relations",
        "franchise_titles",
        ["franchise_id", "from_title_id"],
        ["franchise_id", "title_id"],
        source_schema="ani",
        referent_schema="ani",
    )
    op.create_foreign_key(
        "fk_relation_to_member",
        "media_relations",
        "franchise_titles",
        ["franchise_id", "to_title_id"],
        ["franchise_id", "title_id"],
        source_schema="ani",
        referent_schema="ani",
    )
    op.create_check_constraint(
        "ck_media_relations_private_franchise",
        "media_relations",
        "franchise_id IS NULL OR owner_user_id IS NOT NULL",
        schema="ani",
    )
    # RLS and grants are explicit for each newly owned table. Only organizational
    # records and membership links may be deleted by the runtime role.
    for table in (
        "collections",
        "collection_items",
        "tags",
        "entry_tags",
        "franchises",
        "franchise_titles",
        "release_events",
    ):
        op.execute(f"ALTER TABLE ani.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE ani.{table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY migration_owner ON ani.{table} FOR ALL TO ani_migrator USING (true) WITH CHECK (true)"
        )
        op.execute(
            f"CREATE POLICY tenant_access ON ani.{table} FOR ALL TO ani_app USING (user_id=ani.account_id()) WITH CHECK (user_id=ani.account_id())"
        )
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON ani.{table} TO ani_app")
        if table in ("collections", "collection_items", "tags", "entry_tags", "franchise_titles"):
            op.execute(f"GRANT DELETE ON ani.{table} TO ani_app")
    op.execute(
        "CREATE POLICY own_relation_delete ON ani.media_relations FOR DELETE TO ani_app USING (owner_user_id=ani.account_id())"
    )
    op.execute("GRANT DELETE ON ani.media_relations TO ani_app")
    op.execute("""
        CREATE FUNCTION ani.validate_organization_title() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
        DECLARE title_owner uuid;
        BEGIN
          SELECT owner_user_id INTO title_owner FROM ani.media_titles WHERE id=NEW.title_id;
          IF NOT FOUND OR (title_owner IS NOT NULL AND title_owner <> NEW.user_id) THEN
            RAISE EXCEPTION 'Title is outside the owner scope' USING ERRCODE='23514';
          END IF;
          IF TG_OP='UPDATE' AND (NEW.title_id IS DISTINCT FROM OLD.title_id OR NEW.user_id IS DISTINCT FROM OLD.user_id) THEN
            RAISE EXCEPTION 'Organization identity is immutable' USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END $$;
    """)
    op.execute("REVOKE ALL ON FUNCTION ani.validate_organization_title() FROM PUBLIC")
    for table in ("franchise_titles", "release_events"):
        op.execute(
            f"CREATE TRIGGER validate_organization_title BEFORE INSERT OR UPDATE ON ani.{table} FOR EACH ROW EXECUTE FUNCTION ani.validate_organization_title()"
        )


def downgrade():
    raise RuntimeError("Destructive downgrade disabled; use a tested backup/restore")
