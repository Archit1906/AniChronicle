"""Frozen initial schema: 0002_catalogue."""

from alembic import op

revision = "0002_catalogue"
down_revision = "0001_profiles"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "CREATE TABLE ani.media_titles (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\towner_user_id UUID, \n\tdisplay_title VARCHAR(300) NOT NULL, \n\toriginal_title TEXT, \n\taliases TEXT[] DEFAULT '{}'::text[] NOT NULL, \n\tmedium VARCHAR(10) NOT NULL, \n\treading_type VARCHAR(20), \n\torigin_country VARCHAR(2), \n\tformat VARCHAR(50), \n\tedition_key TEXT, \n\trelease_status VARCHAR(30), \n\tsynopsis TEXT, \n\tcover_url TEXT, \n\tsource_url TEXT, \n\tsource_updated_at TIMESTAMP WITH TIME ZONE, \n\trelease_year INTEGER, \n\tstart_date DATE, \n\tend_date DATE, \n\tepisode_total INTEGER, \n\tchapter_total INTEGER, \n\tvolume_total INTEGER, \n\tsource_rating NUMERIC(8, 3), \n\tsource_rating_scale NUMERIC(8, 3), \n\tmetadata_state VARCHAR(20) DEFAULT 'manual' NOT NULL, \n\trevision BIGINT DEFAULT 1 NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_media_titles PRIMARY KEY (id), \n\tCONSTRAINT ck_media_titles_medium CHECK ((medium='anime' AND reading_type IS NULL AND chapter_total IS NULL\n          AND volume_total IS NULL) OR (medium='reading' AND reading_type IS NOT NULL\n          AND reading_type IN ('manga','manhwa','manhua','unclassified') AND episode_total IS NULL)), \n\tCONSTRAINT ck_media_titles_totals CHECK (episode_total >= 0 AND chapter_total >= 0 AND volume_total >= 0), \n\tCONSTRAINT ck_media_titles_scope CHECK ((metadata_state='manual' AND owner_user_id IS NOT NULL) OR\n          (metadata_state IN ('provider','fixture') AND owner_user_id IS NULL)), \n\tCONSTRAINT ck_media_titles_revision CHECK (revision > 0), \n\tCONSTRAINT fk_media_titles_owner_user_id_profiles FOREIGN KEY(owner_user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute(
        "CREATE INDEX ix_titles_owner_name ON ani.media_titles (owner_user_id, display_title)"
    )
    op.execute(
        "CREATE TABLE ani.external_identifiers (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\ttitle_id UUID NOT NULL, \n\tprovider VARCHAR(50) NOT NULL, \n\tsource_type VARCHAR(50) NOT NULL, \n\tsource_id VARCHAR(200) NOT NULL, \n\tfirst_seen_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tlast_verified_at TIMESTAMP WITH TIME ZONE, \n\tattribution TEXT, \n\tprovenance_ref TEXT, \n\tCONSTRAINT pk_external_identifiers PRIMARY KEY (id), \n\tCONSTRAINT uq_external_identity UNIQUE (provider, source_type, source_id), \n\tCONSTRAINT fk_external_identifiers_title_id_media_titles FOREIGN KEY(title_id) REFERENCES ani.media_titles (id)\n)"
    )
    op.execute(
        "CREATE TABLE ani.media_units (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\ttitle_id UUID NOT NULL, \n\towner_user_id UUID, \n\tunit_kind VARCHAR(10) NOT NULL, \n\tunit_key VARCHAR(200) NOT NULL, \n\tdisplay_label VARCHAR(100) NOT NULL, \n\torder_key BIGINT NOT NULL, \n\tis_extra BOOLEAN DEFAULT false NOT NULL, \n\truntime_seconds INTEGER, \n\tprovider_unit_ref TEXT, \n\tsource TEXT, \n\trevision BIGINT DEFAULT 1 NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_media_units PRIMARY KEY (id), \n\tCONSTRAINT ck_media_units_unit_kind CHECK (unit_kind IN ('episode','chapter','volume')), \n\tCONSTRAINT ck_media_units_runtime CHECK (runtime_seconds > 0), \n\tCONSTRAINT ck_media_units_revision CHECK (revision > 0), \n\tCONSTRAINT uq_unit_title_id UNIQUE (title_id, id), \n\tCONSTRAINT fk_media_units_title_id_media_titles FOREIGN KEY(title_id) REFERENCES ani.media_titles (id), \n\tCONSTRAINT fk_media_units_owner_user_id_profiles FOREIGN KEY(owner_user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute("CREATE INDEX ix_unit_order ON ani.media_units (title_id, unit_kind, order_key)")
    op.execute(
        "CREATE UNIQUE INDEX uq_unit_private_key ON ani.media_units (owner_user_id, title_id, unit_kind, unit_key) WHERE owner_user_id IS NOT NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_unit_shared_key ON ani.media_units (title_id, unit_kind, unit_key) WHERE owner_user_id IS NULL"
    )
    op.execute(
        "CREATE TABLE ani.genres (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tslug VARCHAR(100) NOT NULL, \n\tdisplay_name VARCHAR(100) NOT NULL, \n\tCONSTRAINT pk_genres PRIMARY KEY (id), \n\tCONSTRAINT uq_genres_slug UNIQUE (slug)\n)"
    )
    op.execute(
        "CREATE TABLE ani.media_genres (\n\ttitle_id UUID NOT NULL, \n\tgenre_id UUID NOT NULL, \n\tprovenance TEXT, \n\tCONSTRAINT pk_media_genres PRIMARY KEY (title_id, genre_id), \n\tCONSTRAINT fk_media_genres_title_id_media_titles FOREIGN KEY(title_id) REFERENCES ani.media_titles (id), \n\tCONSTRAINT fk_media_genres_genre_id_genres FOREIGN KEY(genre_id) REFERENCES ani.genres (id)\n)"
    )
    op.execute(
        "CREATE TABLE ani.media_relations (\n\tid UUID DEFAULT gen_random_uuid() NOT NULL, \n\tfrom_title_id UUID NOT NULL, \n\tto_title_id UUID NOT NULL, \n\towner_user_id UUID, \n\trelation_type VARCHAR(40) NOT NULL, \n\tprovenance TEXT, \n\tCONSTRAINT pk_media_relations PRIMARY KEY (id), \n\tCONSTRAINT ck_media_relations_no_self CHECK (from_title_id <> to_title_id), \n\tCONSTRAINT fk_media_relations_from_title_id_media_titles FOREIGN KEY(from_title_id) REFERENCES ani.media_titles (id), \n\tCONSTRAINT fk_media_relations_to_title_id_media_titles FOREIGN KEY(to_title_id) REFERENCES ani.media_titles (id), \n\tCONSTRAINT fk_media_relations_owner_user_id_profiles FOREIGN KEY(owner_user_id) REFERENCES ani.profiles (user_id)\n)"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_relation_private ON ani.media_relations (owner_user_id, from_title_id, to_title_id, relation_type) WHERE owner_user_id IS NOT NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_relation_shared ON ani.media_relations (from_title_id, to_title_id, relation_type) WHERE owner_user_id IS NULL"
    )


def downgrade():
    raise RuntimeError("Destructive downgrade disabled; use a tested backup/restore")
