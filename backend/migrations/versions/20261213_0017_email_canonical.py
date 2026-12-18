"""users.email_canonical: one account per real inbox (Gmail dots and +tags collapsed)

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Same rule as app.auth.repository.canonical_email, in SQL (frozen copy for this migration).
CANONICAL = """
CASE WHEN split_part(lower(email), '@', 2) IN ('gmail.com', 'googlemail.com')
     THEN replace(split_part(split_part(lower(email), '@', 1), '+', 1), '.', '') || '@gmail.com'
     ELSE lower(email) END
"""


def upgrade() -> None:
    op.add_column("users", sa.Column("email_canonical", sa.String(255), nullable=True))
    # Existing accounts that already share an inbox keep working: only the oldest of each
    # group gets the canonical form, the others stay NULL (NULLs don't clash in a unique index).
    op.execute(
        f"""
        UPDATE users u SET email_canonical = c.canonical
        FROM (
            SELECT id, {CANONICAL} AS canonical,
                   row_number() OVER (PARTITION BY {CANONICAL} ORDER BY created_at, id) AS n
            FROM users
        ) c
        WHERE u.id = c.id AND c.n = 1
        """
    )
    op.create_unique_constraint("uq_users_email_canonical", "users", ["email_canonical"])


def downgrade() -> None:
    op.drop_constraint("uq_users_email_canonical", "users", type_="unique")
    op.drop_column("users", "email_canonical")
