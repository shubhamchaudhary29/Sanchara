"""The events table and the guarantees the database itself enforces."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.events.models import Event

INSERT = text(
    "INSERT INTO events "
    "(id, code, name, venue, category, starts_at, ticket_price, seats_available, seat_capacity) "
    "VALUES (gen_random_uuid(), :code, 'Show', 'Hall', :category, now() + interval '7 days', "
    ":price, :seats, GREATEST(:seats, 0))"
)


def insert(db: Session, *, code="EV-1", category="movie", price=100, seats=10) -> None:
    db.execute(INSERT, {"code": code, "category": category, "price": price, "seats": seats})


def test_an_event_round_trips_with_exact_money_and_utc_time(db_session: Session) -> None:
    starts = datetime.now(UTC) + timedelta(days=3)
    event = Event(
        code="CP-DEL",
        name="Coldplay Live",
        venue="JLN Stadium",
        category="movie",
        starts_at=starts,
        ticket_price=Decimal("2499.50"),
        seats_available=500,
    )
    db_session.add(event)
    db_session.flush()
    db_session.expire_all()

    saved = db_session.get(Event, event.id)
    assert saved.ticket_price == Decimal("2499.50")
    assert saved.starts_at == starts
    assert saved.deleted_at is None


def test_database_rejects_negative_seats(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        insert(db_session, seats=-1)


def test_database_rejects_a_duplicate_code(db_session: Session) -> None:
    insert(db_session, code="DUP")

    with pytest.raises(IntegrityError):
        insert(db_session, code="DUP")


def test_database_rejects_a_negative_price(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        insert(db_session, price=-5)


def test_database_rejects_an_unknown_category(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        insert(db_session, category="circus")
