"""GET /api/bookings/me?when=upcoming|past: the server decides which tab a booking belongs to."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.test_bookings_mine import add_booking


def ids(response) -> set[str]:
    return {b["id"] for b in response.json()["items"]}


def setup(db: Session, make_user, make_event):
    me, headers = make_user()
    ahead = make_event(days=3, name="Ahead")
    started = make_event(days=-1, name="Started")
    bookings = {
        "confirmed_ahead": add_booking(db, me, ahead, minutes_ago=5),
        "pending_ahead": add_booking(db, me, ahead, minutes_ago=4, status="pending_payment"),
        "cancelled_ahead": add_booking(db, me, ahead, minutes_ago=3, status="cancelled"),
        "expired_ahead": add_booking(db, me, ahead, minutes_ago=2, status="expired"),
        "confirmed_started": add_booking(db, me, started, minutes_ago=60),
    }
    return headers, {k: str(v.id) for k, v in bookings.items()}


def test_upcoming_is_live_bookings_for_events_still_ahead(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    headers, b = setup(db_session, make_user, make_event)

    response = client.get("/api/bookings/me?when=upcoming", headers=headers)

    assert response.status_code == 200
    assert ids(response) == {b["confirmed_ahead"], b["pending_ahead"]}
    assert response.json()["total"] == 2


def test_past_is_everything_else(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    headers, b = setup(db_session, make_user, make_event)

    response = client.get("/api/bookings/me?when=past", headers=headers)

    assert ids(response) == {b["cancelled_ahead"], b["expired_ahead"], b["confirmed_started"]}
    assert response.json()["total"] == 3


def test_without_when_every_booking_is_listed(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    headers, b = setup(db_session, make_user, make_event)

    response = client.get("/api/bookings/me", headers=headers)

    assert ids(response) == set(b.values())
    assert response.json()["total"] == 5


def test_an_unknown_when_is_rejected(client: TestClient, user_headers) -> None:
    response = client.get("/api/bookings/me?when=someday", headers=user_headers)

    assert response.status_code == 422
