"""The bookings table and its database-level guarantees."""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bookings.models import Booking


def add_booking(db: Session, user, event, *, tickets=2, key=None, status="confirmed") -> Booking:
    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=tickets,
        unit_price=Decimal("500.00"),
        total_price=Decimal("500.00") * tickets,
        status=status,
        idempotency_key=key,
    )
    db.add(booking)
    db.flush()
    return booking


def test_a_booking_stores_user_event_tickets_total_time_and_status(
    db_session: Session, make_user, make_event
) -> None:
    user, _ = make_user()
    event = make_event()

    booking = add_booking(db_session, user, event, tickets=3)
    db_session.expire_all()

    saved = db_session.get(Booking, booking.id)
    assert saved.user_id == user.id
    assert saved.event_id == event.id
    assert saved.tickets == 3
    assert saved.unit_price == Decimal("500.00")
    assert saved.total_price == Decimal("1500.00")
    assert saved.status == "confirmed"
    assert saved.booked_at is not None
    assert saved.cancelled_at is None


def test_database_rejects_zero_tickets(db_session: Session, make_user, make_event) -> None:
    user, _ = make_user()

    with pytest.raises(IntegrityError):
        add_booking(db_session, user, make_event(), tickets=0)


def test_database_rejects_an_unknown_status(db_session: Session, make_user, make_event) -> None:
    user, _ = make_user()

    with pytest.raises(IntegrityError):
        add_booking(db_session, user, make_event(), status="pending")


def test_idempotency_key_is_unique_per_user(db_session: Session, make_user, make_event) -> None:
    user, _ = make_user()
    event = make_event()
    add_booking(db_session, user, event, key="key-1")

    with pytest.raises(IntegrityError):
        add_booking(db_session, user, event, key="key-1")


def test_bookings_without_a_key_and_other_users_keys_do_not_clash(
    db_session: Session, make_user, make_event
) -> None:
    alice, _ = make_user()
    bob, _ = make_user()
    event = make_event()

    add_booking(db_session, alice, event)
    add_booking(db_session, alice, event)
    add_booking(db_session, alice, event, key="shared")
    add_booking(db_session, bob, event, key="shared")


def test_an_event_with_bookings_cannot_be_hard_deleted(
    db_session: Session, make_user, make_event
) -> None:
    user, _ = make_user()
    event = make_event()
    add_booking(db_session, user, event)

    with pytest.raises(IntegrityError):
        db_session.execute(text("DELETE FROM events WHERE id = :id"), {"id": event.id})


def test_booking_ids_are_uuids(db_session: Session, make_user, make_event) -> None:
    user, _ = make_user()

    assert isinstance(add_booking(db_session, user, make_event()).id, uuid.UUID)
