"""DELETE /api/events/{id}: a soft delete, blocked while confirmed bookings exist."""

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.events.models import Event


def add_booking(db: Session, user, event, status: str) -> None:
    db.add(
        Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=1,
            status=status,
            unit_price=Decimal("500.00"),
            total_price=Decimal("500.00"),
        )
    )
    db.flush()


def test_soft_delete_hides_the_event_but_keeps_the_row(
    client: TestClient, db_session: Session, admin_headers: dict, user_headers: dict, make_event
) -> None:
    event = make_event(name="Going away")

    response = client.delete(f"/api/events/{event.id}", headers=admin_headers)

    assert response.status_code == 204
    listed = client.get("/api/events", headers=user_headers).json()["items"]
    searched = client.get("/api/events/search?q=going", headers=user_headers).json()["items"]
    assert listed == [] and searched == []
    db_session.expire_all()
    assert db_session.get(Event, event.id).deleted_at is not None


def test_confirmed_bookings_block_the_delete(
    client: TestClient, db_session: Session, admin_headers: dict, make_user, make_event
) -> None:
    user, _ = make_user()
    event = make_event()
    add_booking(db_session, user, event, "confirmed")

    response = client.delete(f"/api/events/{event.id}", headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_HAS_BOOKINGS"
    db_session.expire_all()
    assert db_session.get(Event, event.id).deleted_at is None


def test_an_event_with_only_cancelled_bookings_can_be_deleted(
    client: TestClient, db_session: Session, admin_headers: dict, make_user, make_event
) -> None:
    user, _ = make_user()
    event = make_event()
    add_booking(db_session, user, event, "cancelled")

    assert client.delete(f"/api/events/{event.id}", headers=admin_headers).status_code == 204


def test_a_deleted_event_cannot_be_booked_or_deleted_again(
    client: TestClient, admin_headers: dict, user_headers: dict, make_event
) -> None:
    event = make_event(seats=10)
    client.delete(f"/api/events/{event.id}", headers=admin_headers)

    booked = client.post(f"/api/events/{event.id}/book", json={"tickets": 1}, headers=user_headers)
    again = client.delete(f"/api/events/{event.id}", headers=admin_headers)

    assert booked.status_code == 404
    assert again.status_code == 404


def test_deleting_an_unknown_event_returns_404(client: TestClient, admin_headers: dict) -> None:
    assert client.delete(f"/api/events/{uuid.uuid4()}", headers=admin_headers).status_code == 404


def test_a_normal_user_cannot_delete_events(
    client: TestClient, user_headers: dict, make_event
) -> None:
    event = make_event()

    assert client.delete(f"/api/events/{event.id}", headers=user_headers).status_code == 403
