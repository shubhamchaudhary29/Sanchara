"""PUT /api/events/{id} (admin only)."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient


def test_admin_updates_an_events_details(
    client: TestClient, admin_headers: dict, make_event
) -> None:
    event = make_event(name="Old name", code="OLD-1")

    response = client.put(
        f"/api/events/{event.id}",
        json={"name": "New name", "ticket_price": "999.99", "venue": "Siri Fort"},
        headers=admin_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "New name"
    assert body["ticket_price"] == "999.99"
    assert body["venue"] == "Siri Fort"
    assert body["code"] == "OLD-1"


def test_changing_to_a_code_another_event_uses_returns_409(
    client: TestClient, admin_headers: dict, make_event
) -> None:
    make_event(code="TAKEN")
    event = make_event(code="MINE")

    response = client.put(f"/api/events/{event.id}", json={"code": "TAKEN"}, headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_CODE_TAKEN"


def test_keeping_the_same_code_is_allowed(
    client: TestClient, admin_headers: dict, make_event
) -> None:
    event = make_event(code="SAME")

    response = client.put(
        f"/api/events/{event.id}", json={"code": "SAME", "name": "Renamed"}, headers=admin_headers
    )

    assert response.status_code == 200


def test_seats_cannot_be_changed_through_update(
    client: TestClient, admin_headers: dict, make_event
) -> None:
    event = make_event(seats=10)

    response = client.put(
        f"/api/events/{event.id}", json={"seats_available": 999}, headers=admin_headers
    )

    assert response.status_code == 422


def test_moving_the_start_into_the_past_returns_422(
    client: TestClient, admin_headers: dict, make_event
) -> None:
    event = make_event()
    past = (datetime.now(UTC) - timedelta(hours=1)).isoformat()

    response = client.put(
        f"/api/events/{event.id}", json={"starts_at": past}, headers=admin_headers
    )

    assert response.status_code == 422


def test_unknown_event_returns_404(client: TestClient, admin_headers: dict) -> None:
    response = client.put(f"/api/events/{uuid.uuid4()}", json={"name": "X"}, headers=admin_headers)

    assert response.status_code == 404


def test_a_normal_user_cannot_update_events(
    client: TestClient, user_headers: dict, make_event
) -> None:
    event = make_event()

    response = client.put(f"/api/events/{event.id}", json={"name": "X"}, headers=user_headers)

    assert response.status_code == 403
