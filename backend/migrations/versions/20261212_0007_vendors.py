"""vendors: businesses that apply to sell, and their review status

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "vendors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("business_name", sa.String(120), nullable=False),
        sa.Column("contact_phone", sa.String(20), nullable=False),
        sa.Column("categories", postgresql.ARRAY(sa.String(10)), nullable=False),
        sa.Column("status", sa.String(10), nullable=False, server_default="pending"),
        sa.Column("status_reason", sa.String(500), nullable=True),
        sa.Column(
            "reviewed_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("user_id", name="uq_vendors_user_id"),
        sa.CheckConstraint(
            "categories <@ ARRAY['movie', 'train', 'bus', 'flight']::varchar[] "
            "AND cardinality(categories) >= 1",
            name="ck_vendors_categories",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'verified', 'rejected', 'suspended')", name="ck_vendors_status"
        ),
    )
    op.create_index("ix_vendors_status", "vendors", ["status"])


def downgrade() -> None:
    op.drop_index("ix_vendors_status", table_name="vendors")
    op.drop_table("vendors")
