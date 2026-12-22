"""Add non-destructive library archival and private manual genre metadata."""

import sqlalchemy as sa
from alembic import op

revision = "0005_core_release"
down_revision = "0004_policies"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "library_entries", sa.Column("archived_at", sa.DateTime(timezone=True)), schema="ani"
    )
    op.add_column(
        "media_titles",
        sa.Column(
            "manual_genres",
            sa.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
        schema="ani",
    )


def downgrade():
    raise RuntimeError("Destructive downgrade disabled; use a tested backup/restore")
