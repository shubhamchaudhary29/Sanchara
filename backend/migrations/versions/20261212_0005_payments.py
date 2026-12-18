"""payments: booking states, amounts in paise, payments and refunds tables

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATES = "('pending_payment', 'confirmed', 'cancelled', 'expired')"


def upgrade() -> None:
    op.alter_column("bookings", "status", type_=sa.String(20))
    op.drop_constraint("ck_bookings_status", "bookings", type_="check")
    op.create_check_constraint("ck_bookings_status", "bookings", f"status IN {STATES}")
    op.drop_constraint("ck_bookings_tickets_positive", "bookings", type_="check")
    op.create_check_constraint(
        "ck_bookings_tickets_one_to_ten", "bookings", "tickets BETWEEN 1 AND 10"
    )
    op.add_column("bookings", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("bookings", sa.Column("provider_order_id", sa.String(64), nullable=True))
    op.add_column("bookings", sa.Column("amount_paise", sa.BigInteger(), nullable=True))
    op.add_column(
        "bookings",
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
    )
    op.create_unique_constraint("uq_bookings_provider_order_id", "bookings", ["provider_order_id"])
    # One unpaid hold per user per event, so nobody can sit on every seat.
    op.create_index(
        "uq_bookings_one_pending_per_user_event",
        "bookings",
        ["user_id", "event_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending_payment'"),
    )
    op.create_index(
        "ix_bookings_pending_expires_at",
        "bookings",
        ["expires_at"],
        postgresql_where=sa.text("status = 'pending_payment'"),
    )

    op.create_table(
        "payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "booking_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("bookings.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("provider_payment_id", sa.String(64), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="captured"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("provider_payment_id", name="uq_payments_provider_payment_id"),
        sa.CheckConstraint("amount_paise > 0", name="ck_payments_amount_positive"),
    )
    op.create_table(
        "refunds",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "booking_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("bookings.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("provider_payment_id", sa.String(64), nullable=False),
        sa.Column("provider_refund_id", sa.String(64), nullable=True),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("booking_id", name="uq_refunds_booking_id"),
        sa.CheckConstraint("status IN ('pending', 'processed')", name="ck_refunds_status"),
        sa.CheckConstraint("amount_paise > 0", name="ck_refunds_amount_positive"),
    )
    op.create_index(
        "ix_refunds_pending",
        "refunds",
        ["created_at"],
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index("ix_refunds_pending", table_name="refunds")
    op.drop_table("refunds")
    op.drop_table("payments")
    op.drop_index("ix_bookings_pending_expires_at", table_name="bookings")
    op.drop_index("uq_bookings_one_pending_per_user_event", table_name="bookings")
    op.drop_constraint("uq_bookings_provider_order_id", "bookings", type_="unique")
    for column in ("currency", "amount_paise", "provider_order_id", "expires_at"):
        op.drop_column("bookings", column)
    op.drop_constraint("ck_bookings_tickets_one_to_ten", "bookings", type_="check")
    op.create_check_constraint("ck_bookings_tickets_positive", "bookings", "tickets > 0")
    op.drop_constraint("ck_bookings_status", "bookings", type_="check")
    op.create_check_constraint(
        "ck_bookings_status", "bookings", "status IN ('confirmed', 'cancelled')"
    )
    op.alter_column("bookings", "status", type_=sa.String(10))
