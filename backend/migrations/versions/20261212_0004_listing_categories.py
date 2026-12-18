"""listing categories: movie, train, bus, flight, with routes and import keys

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROUTE_RULE = (
    "(category = 'movie' AND origin IS NULL AND destination IS NULL AND arrives_at IS NULL)"
    " OR (category IN ('train', 'bus', 'flight') AND origin IS NOT NULL"
    " AND destination IS NOT NULL AND arrives_at > starts_at)"
)


def upgrade() -> None:
    # A concert is not a movie: refuse to guess, and ask for a reseed instead.
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM events
                     WHERE category IN ('concert', 'conference', 'sports', 'theatre')) THEN
            RAISE EXCEPTION 'events with v1 categories exist; reseed the database for v2 '
                            '(drop it, migrate, then make seed)';
          END IF;
        END $$;
        """
    )
    op.drop_constraint("ck_events_category", "events", type_="check")
    op.drop_constraint("ck_events_price_non_negative", "events", type_="check")
    op.add_column("events", sa.Column("origin", sa.String(120), nullable=True))
    op.add_column("events", sa.Column("destination", sa.String(120), nullable=True))
    op.add_column("events", sa.Column("arrives_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("events", sa.Column("operator", sa.String(120), nullable=True))
    op.add_column(
        "events",
        sa.Column("source", sa.String(20), nullable=False, server_default="manual"),
    )
    op.add_column("events", sa.Column("external_id", sa.String(120), nullable=True))
    op.create_check_constraint(
        "ck_events_category", "events", "category IN ('movie', 'train', 'bus', 'flight')"
    )
    op.create_check_constraint("ck_events_route", "events", ROUTE_RULE)
    op.create_check_constraint(
        "ck_events_price_zero_or_at_least_one", "events", "ticket_price = 0 OR ticket_price >= 1"
    )
    op.create_unique_constraint("uq_events_source_external_id", "events", ["source", "external_id"])


def downgrade() -> None:
    op.drop_constraint("uq_events_source_external_id", "events", type_="unique")
    op.drop_constraint("ck_events_price_zero_or_at_least_one", "events", type_="check")
    op.drop_constraint("ck_events_route", "events", type_="check")
    op.drop_constraint("ck_events_category", "events", type_="check")
    for column in ("external_id", "source", "operator", "arrives_at", "destination", "origin"):
        op.drop_column("events", column)
    op.create_check_constraint("ck_events_price_non_negative", "events", "ticket_price >= 0")
    op.create_check_constraint(
        "ck_events_category",
        "events",
        "category IN ('concert', 'conference', 'sports', 'theatre')",
    )
