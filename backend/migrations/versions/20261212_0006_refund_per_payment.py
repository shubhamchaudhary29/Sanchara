"""refunds: one per Razorpay payment, not one per booking

A customer can pay twice for the same booking (a retry in checkout); each payment that
doesn't confirm the booking is refunded on its own.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_refunds_booking_id", "refunds", type_="unique")
    op.create_unique_constraint(
        "uq_refunds_provider_payment_id", "refunds", ["provider_payment_id"]
    )
    op.create_index("ix_refunds_booking_id", "refunds", ["booking_id"])


def downgrade() -> None:
    op.drop_index("ix_refunds_booking_id", table_name="refunds")
    op.drop_constraint("uq_refunds_provider_payment_id", "refunds", type_="unique")
    op.create_unique_constraint("uq_refunds_booking_id", "refunds", ["booking_id"])
