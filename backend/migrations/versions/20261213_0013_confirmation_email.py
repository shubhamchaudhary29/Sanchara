"""bookings: track the ticket email (claimed by a sender, then sent)

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "bookings", sa.Column("confirmation_claimed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "bookings", sa.Column("confirmation_sent_at", sa.DateTime(timezone=True), nullable=True)
    )
    # Bookings confirmed before this feature count as already emailed, so the sweep
    # doesn't suddenly mail everyone their old tickets.
    op.execute("UPDATE bookings SET confirmation_sent_at = booked_at WHERE status = 'confirmed'")
    op.create_index(
        "ix_bookings_confirmation_due",
        "bookings",
        ["booked_at"],
        postgresql_where=sa.text("status = 'confirmed' AND confirmation_sent_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_bookings_confirmation_due", table_name="bookings")
    op.drop_column("bookings", "confirmation_sent_at")
    op.drop_column("bookings", "confirmation_claimed_at")
