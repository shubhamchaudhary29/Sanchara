"""POST /api/events (admin only)."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.conftest import event_payload


def test_admin_creates_an_event(client: TestClient, admin_headers: dict) -> None:
    response = client.post("/api/events", json=event_payload(), headers=admin_headers)

    assert response.status_code == 201
    event = response.json()
    assert event["id"]
    assert event["code"] == "CP-DEL-2026"
    assert event["category"] == "concert"
    assert event["ticket_price"] == "2500.00"
    assert event["seats_available"] == 500
    assert event["can_book"] is True


def test_duplicate_code_returns_409(client: TestClient, admin_headers: dict) -> None:
    client.post("/api/events", json=event_payload(), headers=admin_headers)

    response = client.post(
        "/api/events", json=event_payload(name="Another show"), headers=admin_headers
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_CODE_TAKEN"


def test_start_time_in_the_past_returns_422(client: TestClient, admin_headers: dict) -> None:
    yesterday = (datetime.now(UTC) - timedelta(days=1)).isoformat()

    response = client.post(
        "/api/events", json=event_payload(starts_at=yesterday), headers=admin_headers
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_negative_price_or_seats_return_422(client: TestClient, admin_headers: dict) -> None:
    for bad in ({"ticket_price": "-1.00"}, {"seats_available": -5}, {"category": "circus"}):
        response = client.post("/api/events", json=event_payload(**bad), headers=admin_headers)
        assert response.status_code == 422, bad


def test_a_normal_user_cannot_create_events(client: TestClient, user_headers: dict) -> None:
    response = client.post("/api/events", json=event_payload(), headers=user_headers)

    assert response.status_code == 403


def test_creating_an_event_requires_login(client: TestClient) -> None:
    response = client.post("/api/events", json=event_payload())

    assert response.status_code == 401
