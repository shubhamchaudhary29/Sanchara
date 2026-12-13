"""email_sends: count sign-up codes separately from the overall daily total

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "email_sends", sa.Column("kind", sa.String(10), nullable=False, server_default="all")
    )
    op.drop_constraint("email_sends_pkey", "email_sends", type_="primary")
    op.create_primary_key("email_sends_pkey", "email_sends", ["day", "kind"])


def downgrade() -> None:
    op.execute("DELETE FROM email_sends WHERE kind <> 'all'")
    op.drop_constraint("email_sends_pkey", "email_sends", type_="primary")
    op.create_primary_key("email_sends_pkey", "email_sends", ["day"])
    op.drop_column("email_sends", "kind")
