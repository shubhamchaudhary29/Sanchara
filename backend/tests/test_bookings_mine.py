"""GET /api/bookings/me: the caller's own bookings, newest first."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.bookings.models import Booking


def add_booking(db: Session, user, event, *, minutes_ago: int, status: str = "confirmed"):
    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=2,
        unit_price=Decimal("500.00"),
        total_price=Decimal("1000.00"),
        status=status,
        booked_at=datetime.now(UTC) - timedelta(minutes=minutes_ago),
    )
    db.add(booking)
    db.flush()
    return booking


def test_lists_only_my_bookings_newest_first(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    me, headers = make_user()
    someone_else, _ = make_user()
    event = make_event(name="Coldplay Live", venue="JLN Stadium")
    older = add_booking(db_session, me, event, minutes_ago=30)
    newer = add_booking(db_session, me, event, minutes_ago=5)
    add_booking(db_session, someone_else, event, minutes_ago=1)

    response = client.get("/api/bookings/me", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert [b["id"] for b in body["items"]] == [str(newer.id), str(older.id)]
    assert body["total"] == 2
    first = body["items"][0]
    assert first["event"]["name"] == "Coldplay Live"
    assert first["event"]["venue"] == "JLN Stadium"
    assert first["event"]["starts_at"]
    assert first["total_price"] == "1000.00"


def test_can_cancel_is_true_only_for_confirmed_bookings_of_upcoming_events(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    me, headers = make_user()
    upcoming = make_event(days=3)
    started = make_event(days=-0.1)
    add_booking(db_session, me, upcoming, minutes_ago=3)
    add_booking(db_session, me, upcoming, minutes_ago=2, status="cancelled")
    add_booking(db_session, me, started, minutes_ago=1)

    items = client.get("/api/bookings/me", headers=headers).json()["items"]

    assert [(b["status"], b["can_cancel"]) for b in items] == [
        ("confirmed", False),
        ("cancelled", False),
        ("confirmed", True),
    ]


def test_my_bookings_are_paginated(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    me, headers = make_user()
    event = make_event()
    for minutes in range(5):
        add_booking(db_session, me, event, minutes_ago=minutes)

    body = client.get("/api/bookings/me?limit=2&offset=1", headers=headers).json()

    assert len(body["items"]) == 2
    assert body["total"] == 5


def test_my_bookings_requires_login(client: TestClient) -> None:
    assert client.get("/api/bookings/me").status_code == 401
