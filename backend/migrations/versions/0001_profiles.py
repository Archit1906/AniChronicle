"""Frozen initial schema: 0001_profiles."""

from alembic import op

revision = "0001_profiles"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA ani")
    op.execute("REVOKE ALL ON SCHEMA ani FROM PUBLIC")
    op.execute(
        "CREATE TABLE ani.profiles (\n\tuser_id UUID NOT NULL, \n\tdisplay_name VARCHAR(100) NOT NULL, \n\tavatar_url TEXT, \n\ttime_zone VARCHAR(80) DEFAULT 'UTC' NOT NULL, \n\ttheme VARCHAR(10) DEFAULT 'system' NOT NULL, \n\tpreferences JSONB DEFAULT '{}'::jsonb NOT NULL, \n\taccount_state VARCHAR(20) DEFAULT 'active' NOT NULL, \n\trevision BIGINT DEFAULT 1 NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tCONSTRAINT pk_profiles PRIMARY KEY (user_id), \n\tCONSTRAINT ck_profiles_theme CHECK (theme IN ('system','light','dark')), \n\tCONSTRAINT ck_profiles_state CHECK (account_state IN ('active','deletion_pending')), \n\tCONSTRAINT ck_profiles_revision CHECK (revision > 0)\n)"
    )


def downgrade():
    raise RuntimeError("Destructive downgrade disabled; use a tested backup/restore")
