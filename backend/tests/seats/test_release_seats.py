"""A seat is held by exactly one live booking, and freed exactly once."""

import threading
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.bookings.models import BookingSeat
from app.bookings.repository import BookingRepository
from app.bookings.service import BookingService
from app.core.errors import ConflictError
from app.events.models import Event
from app.events.repository import EventRepository


def seat_rows(db: Session, event_id) -> list[str]:
    db.expire_all()
    return sorted(
        db.scalars(select(BookingSeat.seat_label).where(BookingSeat.event_id == event_id))
    )


def pick(client: TestClient, headers: dict, event_id, seats: list[str]):
    return client.post(f"/api/events/{event_id}/book", json={"seats": seats}, headers=headers)


def race_for_one_seat(committed_db) -> tuple[list[str], int, int]:
    """Two users try to book seat A7 of a fresh 24-seat show at the same instant."""
    with committed_db() as s:
        users = [
            User(name=f"R{i}", email=f"r{i}-{uuid.uuid4().hex[:6]}@x.com", password_hash="x")
            for i in range(2)
        ]
        event = Event(
            code=f"SEAT-{uuid.uuid4().hex[:6]}",
            name="Show",
            venue="Hall",
            category="movie",
            starts_at=datetime.now(UTC) + timedelta(days=1),
            ticket_price=Decimal("200.00"),
            seats_available=24,
        )
        s.add_all([*users, event])
        s.commit()
        user_ids, event_id = [u.id for u in users], event.id

    start = threading.Barrier(2)
    outcomes: list[str] = []

    def buy(user_id) -> None:
        with committed_db() as session:
            service = BookingService(EventRepository(session), BookingRepository(session))
            start.wait()
            try:
                service.book(user_id=user_id, event_id=event_id, tickets=1, seats=["A7"])
                session.commit()
                outcomes.append("booked")
            except ConflictError as exc:
                session.rollback()
                outcomes.append(exc.code)

    threads = [threading.Thread(target=buy, args=(u,)) for u in user_ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    with committed_db() as s:
        seats_left = s.scalar(select(Event.seats_available).where(Event.id == event_id))
        rows = s.scalar(
            select(func.count()).select_from(BookingSeat).where(BookingSeat.event_id == event_id)
        )
    return sorted(outcomes), seats_left, rows


def test_two_people_racing_for_one_seat_exactly_one_gets_it(committed_db) -> None:
    for attempt in range(10):
        assert race_for_one_seat(committed_db) == (["SEAT_TAKEN", "booked"], 23, 1), attempt


def test_cancelling_frees_the_seat_at_once_and_a_second_cancel_frees_nothing(
    client: TestClient, user_headers: dict, make_user, make_event, db_session: Session
) -> None:
    event = make_event(seats=24)
    booking = pick(client, user_headers, event.id, ["B4"]).json()

    client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)
    assert seat_rows(db_session, event.id) == []
    again = client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)

    assert again.status_code == 409
    db_session.refresh(event)
    assert event.seats_available == 24
    _, other = make_user()
    assert pick(client, other, event.id, ["B4"]).status_code == 201


def test_the_sweeper_frees_the_seats_of_expired_holds(
    pay_client: TestClient, user_headers: dict, make_event, db_session: Session
) -> None:
    event = make_event(seats=24)
    pick(pay_client, user_headers, event.id, ["A1", "A2"])
    assert seat_rows(db_session, event.id) == ["A1", "A2"]

    BookingRepository(db_session).expire_holds(now=datetime.now(UTC) + timedelta(minutes=11))

    assert seat_rows(db_session, event.id) == []


def test_a_failed_order_frees_the_seats_it_held(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    event = make_event(seats=24)
    gateway.fail_orders = True

    assert pick(pay_client, user_headers, event.id, ["A5"]).status_code == 503
    assert seat_rows(db_session, event.id) == []


def test_two_sweepers_free_held_seats_once(committed_db) -> None:
    with committed_db() as s:
        user = User(name="H", email=f"h-{uuid.uuid4().hex[:6]}@x.com", password_hash="x")
        event = Event(
            code=f"SWS-{uuid.uuid4().hex[:6]}",
            name="Show",
            venue="Hall",
            category="movie",
            starts_at=datetime.now(UTC) + timedelta(days=1),
            ticket_price=Decimal("100.00"),
            seats_available=24,
        )
        s.add_all([user, event])
        s.commit()
        service = BookingService(EventRepository(s), BookingRepository(s))
        service.book(
            user_id=user.id,
            event_id=event.id,
            tickets=3,
            seats=["A1", "A2", "A3"],
            hold_until=datetime.now(UTC) - timedelta(seconds=1),
        )
        s.commit()
        event_id = event.id

    start = threading.Barrier(2)

    def sweep() -> None:
        with committed_db() as session:
            start.wait()
            BookingRepository(session).expire_holds(now=datetime.now(UTC))
            session.commit()

    threads = [threading.Thread(target=sweep) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    with committed_db() as s:
        assert s.scalar(select(Event.seats_available).where(Event.id == event_id)) == 24
        assert s.scalar(select(func.count()).select_from(BookingSeat)) == 0
