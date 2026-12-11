"""POST /api/events/{id}/book: the booking rules from the brief."""

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.bookings.models import Booking


def book(client: TestClient, headers: dict, event_id, tickets) -> object:
    return client.post(f"/api/events/{event_id}/book", json={"tickets": tickets}, headers=headers)


def test_booking_succeeds_records_the_total_and_takes_the_seats(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    user, headers = make_user()
    event = make_event(seats=10, ticket_price=Decimal("750.00"))

    response = book(client, headers, event.id, 3)

    assert response.status_code == 201
    body = response.json()
    assert body["event_id"] == str(event.id)
    assert body["user_id"] == str(user.id)
    assert body["tickets"] == 3
    assert body["unit_price"] == "750.00"
    assert body["total_price"] == "2250.00"
    assert body["status"] == "confirmed"
    assert body["booked_at"]
    db_session.refresh(event)
    assert event.seats_available == 7


def test_ticket_count_must_be_a_whole_number_of_at_least_one(
    client: TestClient, db_session: Session, user_headers: dict, make_event
) -> None:
    event = make_event(seats=10)

    for bad in (0, -1, 2.5, "2", None):
        response = book(client, user_headers, event.id, bad)
        assert response.status_code == 422, bad
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    db_session.refresh(event)
    assert event.seats_available == 10


def test_booking_more_than_available_returns_409_and_keeps_seats(
    client: TestClient, db_session: Session, user_headers: dict, make_event
) -> None:
    event = make_event(seats=3)

    response = book(client, user_headers, event.id, 5)

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "NOT_ENOUGH_SEATS"
    assert error["details"] == {"requested": 5, "available": 3}
    db_session.refresh(event)
    assert event.seats_available == 3


def test_an_event_that_has_started_cannot_be_booked(
    client: TestClient, db_session: Session, user_headers: dict, make_event
) -> None:
    event = make_event(days=-0.01, seats=10)

    response = book(client, user_headers, event.id, 1)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_STARTED"
    db_session.refresh(event)
    assert event.seats_available == 10


def test_booking_an_unknown_event_returns_404(client: TestClient, user_headers: dict) -> None:
    assert book(client, user_headers, uuid.uuid4(), 1).status_code == 404


def test_the_total_keeps_the_price_at_booking_time(
    client: TestClient, db_session: Session, user_headers: dict, admin_headers: dict, make_event
) -> None:
    event = make_event(seats=10, ticket_price=Decimal("500.00"))
    booking_id = book(client, user_headers, event.id, 2).json()["id"]

    client.put(f"/api/events/{event.id}", json={"ticket_price": "900.00"}, headers=admin_headers)

    booking = db_session.get(Booking, uuid.UUID(booking_id))
    assert booking.unit_price == Decimal("500.00")
    assert booking.total_price == Decimal("1000.00")


def test_booking_requires_login(client: TestClient, make_event) -> None:
    event = make_event()

    assert client.post(f"/api/events/{event.id}/book", json={"tickets": 1}).status_code == 401
