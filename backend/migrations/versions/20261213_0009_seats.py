"""seats: capacity per listing, and one row per held or sold seat

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-13
"""

import math
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# A frozen copy of the labelling rules at the time of this migration (app code may change later).
COLUMNS = {"movie": 12, "bus": 3, "train": 8, "flight": 6}


def _row_name(index: int) -> str:
    name, index = "", index + 1
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


def _labels(category: str, capacity: int) -> list[str]:
    columns = COLUMNS[category]
    out = []
    for r in range(math.ceil(capacity / columns)):
        for c in range(columns):
            if category == "movie":
                out.append(f"{_row_name(r)}{c + 1}")
            elif category == "flight":
                out.append(f"{r + 1}{'ABCDEF'[c]}")
            else:
                out.append(str(r * columns + c + 1))
    return out[:capacity]


def upgrade() -> None:
    op.add_column("events", sa.Column("seat_capacity", sa.Integer(), nullable=True))
    op.add_column(
        "bookings", sa.Column("seat_labels", postgresql.ARRAY(sa.String(8)), nullable=True)
    )
    op.create_table(
        "booking_seats",
        sa.Column(
            "event_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("events.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("seat_label", sa.String(8), primary_key=True),
        sa.Column(
            "booking_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
    )
    op.create_index("ix_booking_seats_booking_id", "booking_seats", ["booking_id"])

    conn = op.get_bind()
    # Capacity = seats still for sale + seats held or sold now.
    conn.execute(
        sa.text(
            """
            UPDATE events SET seat_capacity = seats_available + COALESCE((
                SELECT sum(tickets) FROM bookings
                WHERE bookings.event_id = events.id
                  AND bookings.status IN ('pending_payment', 'confirmed')
            ), 0)
            """
        )
    )
    # Give every live booking seats, oldest booking first.
    events = conn.execute(
        sa.text(
            "SELECT DISTINCT e.id, e.category, e.seat_capacity FROM events e "
            "JOIN bookings b ON b.event_id = e.id "
            "WHERE b.status IN ('pending_payment', 'confirmed')"
        )
    ).all()
    for event_id, category, capacity in events:
        free = iter(_labels(category, capacity))
        bookings = conn.execute(
            sa.text(
                "SELECT id, tickets FROM bookings WHERE event_id = :e "
                "AND status IN ('pending_payment', 'confirmed') ORDER BY booked_at, id"
            ),
            {"e": event_id},
        ).all()
        for booking_id, tickets in bookings:
            seats = [next(free) for _ in range(tickets)]
            conn.execute(
                sa.text("UPDATE bookings SET seat_labels = :s WHERE id = :b"),
                {"s": seats, "b": booking_id},
            )
            for seat in seats:
                conn.execute(
                    sa.text(
                        "INSERT INTO booking_seats (event_id, seat_label, booking_id) "
                        "VALUES (:e, :s, :b)"
                    ),
                    {"e": event_id, "s": seat, "b": booking_id},
                )

    op.alter_column("events", "seat_capacity", nullable=False)
    op.create_check_constraint(
        "ck_events_seats_within_capacity", "events", "seats_available <= seat_capacity"
    )


def downgrade() -> None:
    op.drop_constraint("ck_events_seats_within_capacity", "events", type_="check")
    op.drop_index("ix_booking_seats_booking_id", table_name="booking_seats")
    op.drop_table("booking_seats")
    op.drop_column("bookings", "seat_labels")
    op.drop_column("events", "seat_capacity")
