"""pending_signups and email_throttle: no account exists until the emailed code is right

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "pending_signups",
        sa.Column("email", sa.String(255), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("code_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("attempts >= 0", name="ck_pending_signups_attempts"),
        sa.CheckConstraint("email = lower(email)", name="ck_pending_signups_email_lower"),
    )
    op.create_table(
        "email_throttle",
        sa.Column("email", sa.String(255), primary_key=True),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sends_on", sa.Date(), nullable=False),
        sa.Column("sends_today", sa.Integer(), nullable=False),
        sa.CheckConstraint("sends_today >= 0", name="ck_email_throttle_sends_today"),
    )


def downgrade() -> None:
    op.drop_table("email_throttle")
    op.drop_table("pending_signups")
