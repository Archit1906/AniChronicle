"""Add private unit descriptors and lossless historical correction metadata."""

import sqlalchemy as sa
from alembic import op

revision = "0006_advanced_tracking"
down_revision = "0005_core_release"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("media_units", sa.Column("edition", sa.String(80)), schema="ani")
    op.add_column(
        "media_units",
        sa.Column("unit_class", sa.String(12), nullable=False, server_default="standard"),
        schema="ani",
    )
    op.create_check_constraint(
        "ck_media_units_unit_class",
        "media_units",
        "unit_class IN ('standard','prologue','special','bonus','ova')",
        schema="ani",
    )
    op.add_column("progress_events", sa.Column("personal_note", sa.Text()), schema="ani")
    op.add_column(
        "progress_events", sa.Column("previous_completion_event_id", sa.Uuid()), schema="ani"
    )
    op.create_foreign_key(
        "fk_event_previous_completion",
        "progress_events",
        "progress_events",
        ["user_id", "session_id", "unit_id", "previous_completion_event_id"],
        ["user_id", "session_id", "unit_id", "id"],
        source_schema="ani",
        referent_schema="ani",
    )


def downgrade():
    raise RuntimeError("Destructive downgrade disabled; use a tested backup/restore")
