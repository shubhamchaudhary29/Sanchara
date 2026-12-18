"""Unpaid holds expire after 10 minutes and their seats go back on sale, exactly once."""

import threading
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.bookings.models import Booking
from app.bookings.repository import BookingRepository
from app.events.models import Event

NOW = datetime.now(UTC)


def hold(db: Session, user, event, *, tickets=2, expires_in=timedelta(minutes=-1)) -> Booking:
    """An unpaid hold whose seats are already taken from the event."""
    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=tickets,
        unit_price=event.ticket_price,
        total_price=event.ticket_price * tickets,
        amount_paise=int(event.ticket_price * tickets * 100),
        status="pending_payment",
        expires_at=NOW + expires_in,
    )
    db.add(booking)
    event.seats_available -= tickets
    db.flush()
    return booking


def test_an_expired_hold_releases_its_seats_once(
    db_session: Session, make_user, make_event
) -> None:
    user, _ = make_user()
    event = make_event(seats=10)
    booking = hold(db_session, user, event, tickets=3)
    repo = BookingRepository(db_session)

    first = repo.expire_holds(now=NOW)
    second = repo.expire_holds(now=NOW)

    assert (first, second) == (1, 0)
    db_session.refresh(event)
    db_session.refresh(booking)
    assert event.seats_available == 10
    assert booking.status == "expired"


def test_a_hold_that_hasnt_expired_is_left_alone(
    db_session: Session, make_user, make_event
) -> None:
    user, _ = make_user()
    event = make_event(seats=10)
    booking = hold(db_session, user, event, expires_in=timedelta(minutes=5))

    assert BookingRepository(db_session).expire_holds(now=NOW) == 0
    db_session.refresh(booking)
    assert booking.status == "pending_payment"


def test_sweeping_one_event_leaves_other_events_alone(
    db_session: Session, make_user, make_event
) -> None:
    user, _ = make_user()
    this, other = make_event(seats=5), make_event(seats=5)
    hold(db_session, user, this)
    kept = hold(db_session, user, other)

    assert BookingRepository(db_session).expire_holds(now=NOW, event_id=this.id) == 1
    db_session.refresh(kept)
    assert kept.status == "pending_payment"


def test_a_sold_out_event_can_be_booked_once_a_hold_there_expires(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    holder, _ = make_user()
    _, buyer_headers = make_user()
    event = make_event(seats=2)
    hold(db_session, holder, event, tickets=2)
    assert event.seats_available == 0

    response = client.post(
        f"/api/events/{event.id}/book", json={"tickets": 2}, headers=buyer_headers
    )

    assert response.status_code == 201


def test_two_sweepers_at_once_release_every_seat_exactly_once(committed_db) -> None:
    holds_per_event, events = 10, 3
    with committed_db() as s:
        users = [
            User(name=f"U{i}", email=f"u{i}-{uuid.uuid4().hex[:6]}@example.com", password_hash="x")
            for i in range(holds_per_event)
        ]
        evs = [
            Event(
                code=f"SWEEP-{n}",
                name="Show",
                venue="Hall",
                category="movie",
                starts_at=NOW + timedelta(days=1),
                ticket_price=Decimal("100.00"),
                seats_available=0,
                seat_capacity=holds_per_event * 2,  # every seat is held
            )
            for n in range(events)
        ]
        s.add_all([*users, *evs])
        s.flush()
        for ev in evs:
            for user in users:
                s.add(
                    Booking(
                        user_id=user.id,
                        event_id=ev.id,
                        tickets=2,
                        unit_price=Decimal("100.00"),
                        total_price=Decimal("200.00"),
                        amount_paise=20000,
                        status="pending_payment",
                        expires_at=NOW - timedelta(minutes=1),
                    )
                )
        s.commit()

    start = threading.Barrier(2)
    counts: list[int] = []

    def sweeper() -> None:
        with committed_db() as session:
            start.wait()
            total = 0
            while n := BookingRepository(session).expire_holds(now=NOW, batch=7):
                total += n
                session.commit()
            counts.append(total)

    threads = [threading.Thread(target=sweeper) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sum(counts) == holds_per_event * events
    with committed_db() as s:
        seats = s.scalars(select(Event.seats_available)).all()
        pending = s.scalar(
            select(func.count()).select_from(Booking).where(Booking.status == "pending_payment")
        )
    assert seats == [holds_per_event * 2] * events
    assert pending == 0
