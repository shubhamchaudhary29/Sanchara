"""rate_limits: fixed-window counters for login, verify and Google sign-in

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "rate_limits",
        sa.Column("key", sa.String(320), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("hits", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("key", "window_start"),
        sa.CheckConstraint("hits >= 0", name="ck_rate_limits_hits"),
    )


def downgrade() -> None:
    op.drop_table("rate_limits")
