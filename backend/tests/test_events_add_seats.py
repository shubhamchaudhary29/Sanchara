"""POST /api/events/{id}/add-seats (admin only)."""

import uuid

from fastapi.testclient import TestClient


def add_seats(client: TestClient, headers: dict, event_id, seats):
    return client.post(f"/api/events/{event_id}/add-seats", json={"seats": seats}, headers=headers)


def test_admin_adds_seats_to_an_event(client: TestClient, admin_headers: dict, make_event) -> None:
    event = make_event(seats=10)

    response = add_seats(client, admin_headers, event.id, 50)

    assert response.status_code == 200
    assert response.json()["seats_available"] == 60
    assert response.json()["id"] == str(event.id)


def test_adding_seats_reopens_a_sold_out_event(
    client: TestClient, admin_headers: dict, make_event
) -> None:
    event = make_event(seats=0)

    body = add_seats(client, admin_headers, event.id, 5).json()

    assert body["seats_available"] == 5
    assert body["can_book"] is True


def test_seats_must_be_a_whole_number_of_at_least_one(
    client: TestClient, admin_headers: dict, make_event
) -> None:
    event = make_event(seats=10)

    for bad in (0, -3, 2.5, "10", None):
        response = add_seats(client, admin_headers, event.id, bad)
        assert response.status_code == 422, bad


def test_adding_seats_to_an_unknown_event_returns_404(
    client: TestClient, admin_headers: dict
) -> None:
    assert add_seats(client, admin_headers, uuid.uuid4(), 5).status_code == 404


def test_a_normal_user_cannot_add_seats(client: TestClient, user_headers: dict, make_event) -> None:
    event = make_event(seats=10)

    assert add_seats(client, user_headers, event.id, 5).status_code == 403
