"""events.vendor_id: which vendor owns a listing (NULL for platform listings)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "events",
        sa.Column(
            "vendor_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("vendors.id", ondelete="RESTRICT", name="fk_events_vendor_id"),
            nullable=True,
        ),
    )
    op.create_index("ix_events_vendor_id", "events", ["vendor_id"])


def downgrade() -> None:
    op.drop_index("ix_events_vendor_id", table_name="events")
    op.drop_constraint("fk_events_vendor_id", "events", type_="foreignkey")
    op.drop_column("events", "vendor_id")
