"""Many people booking the same event at the same moment must never oversell it.

These tests use real commits and real concurrent connections (no rollback fixture),
because the bug they guard against only exists when transactions overlap.
"""

import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from app.auth.models import User
from app.bookings.models import Booking
from app.bookings.repository import BookingRepository
from app.bookings.service import BookingService
from app.core.errors import ConflictError
from app.events.models import Event
from app.events.repository import EventRepository
from tests.conftest import TEST_DATABASE_URL

BUYERS = 50


@pytest.fixture
def wide_engine(engine: Engine, committed_db):
    """Enough pooled connections for every buyer to hit the database at once."""
    eng = create_engine(TEST_DATABASE_URL, pool_size=BUYERS, max_overflow=0)
    yield eng
    eng.dispose()


def seed(factory, seats: int) -> tuple[list, object]:
    with factory() as s:
        users = [
            User(name=f"Buyer {i}", email=f"buyer{i}@example.com", password_hash="x")
            for i in range(BUYERS)
        ]
        event = Event(
            code="RUSH-1",
            name="Tatkal rush",
            venue="Hall",
            category="concert",
            starts_at=datetime.now(UTC) + timedelta(days=1),
            ticket_price=Decimal("100.00"),
            seats_available=seats,
        )
        s.add_all([*users, event])
        s.commit()
        return [u.id for u in users], event.id


def rush(factory, user_ids, event_id, tickets_each: int) -> tuple[int, int]:
    """Every buyer tries to book at the same instant. Returns (successes, rejections)."""
    start = threading.Barrier(len(user_ids))
    results: list[str] = []
    lock = threading.Lock()

    def buyer(user_id) -> None:
        with factory() as s:
            service = BookingService(EventRepository(s), BookingRepository(s))
            start.wait()
            try:
                service.book(user_id=user_id, event_id=event_id, tickets=tickets_each)
                s.commit()
                outcome = "booked"
            except ConflictError:
                s.rollback()
                outcome = "rejected"
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=buyer, args=(uid,)) for uid in user_ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results.count("booked"), results.count("rejected")


def final_state(factory, event_id) -> tuple[int, int, int]:
    with factory() as s:
        seats = s.scalar(select(Event.seats_available).where(Event.id == event_id))
        count = s.scalar(
            select(func.count()).select_from(Booking).where(Booking.event_id == event_id)
        )
        sold = s.scalar(
            select(func.coalesce(func.sum(Booking.tickets), 0)).where(Booking.event_id == event_id)
        )
        return seats, count, sold


def test_fifty_buyers_for_ten_seats_sell_exactly_ten(wide_engine) -> None:
    factory = sessionmaker(bind=wide_engine)
    user_ids, event_id = seed(factory, seats=10)

    booked, rejected = rush(factory, user_ids, event_id, tickets_each=1)

    seats, bookings, sold = final_state(factory, event_id)
    assert (booked, rejected) == (10, 40)
    assert bookings == 10
    assert sold == 10
    assert seats == 0


def test_bulk_buyers_never_push_seats_below_zero(wide_engine) -> None:
    factory = sessionmaker(bind=wide_engine)
    user_ids, event_id = seed(factory, seats=10)

    booked, _ = rush(factory, user_ids, event_id, tickets_each=3)

    seats, bookings, sold = final_state(factory, event_id)
    assert booked == bookings == 3
    assert sold == 9
    assert seats == 1
