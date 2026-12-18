"""POST /api/bookings/{id}/cancel: only the booker, only before the event starts, only once."""

import threading
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.auth.models import User
from app.bookings.models import Booking
from app.bookings.repository import BookingRepository
from app.bookings.service import BookingService
from app.core.errors import ConflictError
from app.events.models import Event
from app.events.repository import EventRepository


def book(client: TestClient, headers: dict, event_id, tickets: int) -> str:
    response = client.post(
        f"/api/events/{event_id}/book", json={"tickets": tickets}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def cancel(client: TestClient, headers: dict, booking_id):
    return client.post(f"/api/bookings/{booking_id}/cancel", headers=headers)


def test_the_booker_cancels_and_the_seats_come_back(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    _, headers = make_user()
    event = make_event(seats=10)
    booking_id = book(client, headers, event.id, 4)

    response = cancel(client, headers, booking_id)

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["cancelled_at"]
    db_session.refresh(event)
    assert event.seats_available == 10


def test_another_user_cannot_cancel_my_booking(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    _, mine = make_user()
    _, theirs = make_user()
    event = make_event(seats=10)
    booking_id = book(client, mine, event.id, 2)

    response = cancel(client, theirs, booking_id)

    assert response.status_code == 404  # same as a booking that doesn't exist
    db_session.refresh(event)
    assert event.seats_available == 8


def test_a_booking_cannot_be_cancelled_twice(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    _, headers = make_user()
    event = make_event(seats=10)
    booking_id = book(client, headers, event.id, 3)
    cancel(client, headers, booking_id)

    response = cancel(client, headers, booking_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ALREADY_CANCELLED"
    db_session.refresh(event)
    assert event.seats_available == 10


def test_a_booking_cannot_be_cancelled_after_the_event_starts(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    user, headers = make_user()
    event = make_event(days=-0.05, seats=5)
    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=1,
        unit_price=Decimal("500.00"),
        total_price=Decimal("500.00"),
    )
    db_session.add(booking)
    db_session.flush()

    response = cancel(client, headers, booking.id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_STARTED"
    db_session.refresh(event)
    assert event.seats_available == 5


def test_cancelling_an_unknown_booking_returns_404(client: TestClient, user_headers) -> None:
    assert cancel(client, user_headers, uuid.uuid4()).status_code == 404


def test_two_parallel_cancels_return_the_seats_only_once(engine, committed_db) -> None:
    factory = sessionmaker(bind=engine)
    with factory() as s:
        user = User(name="Twice", email="twice@example.com", password_hash="x")
        event = Event(
            code="CANCEL-1",
            name="Show",
            venue="Hall",
            category="movie",
            starts_at=datetime.now(UTC) + timedelta(days=1),
            ticket_price=Decimal("100.00"),
            seats_available=6,
            seat_capacity=10,  # 4 of them are already booked below
        )
        s.add_all([user, event])
        s.flush()
        booking = Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=4,
            unit_price=Decimal("100.00"),
            total_price=Decimal("400.00"),
        )
        s.add(booking)
        s.commit()
        user_id, event_id, booking_id = user.id, event.id, booking.id

    start = threading.Barrier(5)
    outcomes: list[str] = []

    def attempt() -> None:
        with factory() as s:
            service = BookingService(EventRepository(s), BookingRepository(s))
            start.wait()
            try:
                service.cancel(booking_id=booking_id, user_id=user_id)
                s.commit()
                outcomes.append("cancelled")
            except ConflictError:
                s.rollback()
                outcomes.append("refused")

    threads = [threading.Thread(target=attempt) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    with factory() as s:
        seats = s.scalar(select(Event.seats_available).where(Event.id == event_id))
    assert outcomes.count("cancelled") == 1
    assert seats == 10
