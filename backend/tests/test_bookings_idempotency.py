"""An optional Idempotency-Key header makes retried bookings safe."""

import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.auth.models import User
from app.bookings.models import Booking
from app.bookings.repository import BookingRepository
from app.bookings.service import BookingService
from app.events.models import Event
from app.events.repository import EventRepository


def book(client: TestClient, headers: dict, event_id, tickets: int, key: str | None = None):
    if key:
        headers = {**headers, "Idempotency-Key": key}
    return client.post(f"/api/events/{event_id}/book", json={"tickets": tickets}, headers=headers)


def test_repeating_a_request_with_the_same_key_returns_the_same_booking(
    client: TestClient, db_session: Session, user_headers: dict, make_event
) -> None:
    event = make_event(seats=10)

    first = book(client, user_headers, event.id, 2, key="attempt-1")
    retry = book(client, user_headers, event.id, 2, key="attempt-1")

    assert first.status_code == 201
    assert retry.status_code == 200
    assert retry.json()["id"] == first.json()["id"]
    db_session.refresh(event)
    assert event.seats_available == 8


def test_a_new_key_is_a_new_booking(
    client: TestClient, db_session: Session, user_headers: dict, make_event
) -> None:
    event = make_event(seats=10)

    first = book(client, user_headers, event.id, 1, key="attempt-1")
    second = book(client, user_headers, event.id, 1, key="attempt-2")

    assert first.json()["id"] != second.json()["id"]
    db_session.refresh(event)
    assert event.seats_available == 8


def test_requests_without_the_header_work_as_normal_bookings(
    client: TestClient, db_session: Session, user_headers: dict, make_event
) -> None:
    event = make_event(seats=10)

    assert book(client, user_headers, event.id, 1).status_code == 201
    assert book(client, user_headers, event.id, 1).status_code == 201

    db_session.refresh(event)
    assert event.seats_available == 8


def test_two_parallel_requests_with_the_same_key_create_one_booking(engine, committed_db) -> None:
    factory = sessionmaker(bind=engine)
    with factory() as s:
        user = User(name="Retry", email="retry@example.com", password_hash="x")
        event = Event(
            code="IDEM-1",
            name="Show",
            venue="Hall",
            category="concert",
            starts_at=datetime.now(UTC) + timedelta(days=1),
            ticket_price=Decimal("100.00"),
            seats_available=10,
        )
        s.add_all([user, event])
        s.commit()
        user_id, event_id = user.id, event.id

    start = threading.Barrier(5)
    ids: list = []

    def attempt() -> None:
        with factory() as s:
            service = BookingService(EventRepository(s), BookingRepository(s))
            start.wait()
            booking, _ = service.book(
                user_id=user_id, event_id=event_id, tickets=2, idempotency_key="same-key"
            )
            s.commit()
            ids.append(booking.id)

    threads = [threading.Thread(target=attempt) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    with factory() as s:
        count = s.scalar(select(func.count()).select_from(Booking))
        seats = s.scalar(select(Event.seats_available).where(Event.id == event_id))
    assert len(set(ids)) == 1
    assert count == 1
    assert seats == 8
