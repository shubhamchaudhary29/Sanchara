"""Booking the exact seats you picked on the map (movies and buses)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def book(client: TestClient, headers: dict, event_id, seats: list[str], key: str | None = None):
    extra = {"Idempotency-Key": key} if key else {}
    return client.post(
        f"/api/events/{event_id}/book", json={"seats": seats}, headers={**headers, **extra}
    )


def test_booking_two_chosen_seats_confirms_them(
    client: TestClient, user_headers: dict, make_event, db_session: Session
) -> None:
    event = make_event(seats=48)  # rows A to D

    response = book(client, user_headers, event.id, ["C5", "C6"])

    assert response.status_code == 201
    assert response.json()["seat_labels"] == ["C5", "C6"]
    assert response.json()["tickets"] == 2
    db_session.refresh(event)
    assert event.seats_available == 46


def test_a_taken_seat_returns_409_with_the_taken_seats_and_changes_nothing(
    client: TestClient, user_headers: dict, make_user, make_event, db_session: Session
) -> None:
    event = make_event(seats=48)
    _, other = make_user()
    book(client, other, event.id, ["C6"])

    response = book(client, user_headers, event.id, ["C5", "C6"])

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "SEAT_TAKEN"
    assert error["details"]["taken"] == ["C6"]
    db_session.refresh(event)
    assert event.seats_available == 47


@pytest.mark.parametrize(
    "seats",
    [["Z99"], ["A13"], ["C5", "C5"], [], ["B1"] * 11],
)
def test_seats_outside_the_layout_or_repeated_return_422(
    client: TestClient, user_headers: dict, make_event, seats: list[str]
) -> None:
    event = make_event(seats=24)  # rows A and B only

    response = book(client, user_headers, event.id, seats)

    assert response.status_code == 422


def test_trains_and_flights_assign_seats_so_picking_one_returns_422(
    client: TestClient, user_headers: dict, make_event
) -> None:
    flight = make_event(seats=30, category="flight")

    response = book(client, user_headers, flight.id, ["1A"])

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_SEAT"


def test_a_bus_seat_can_be_chosen(client: TestClient, user_headers: dict, make_event) -> None:
    bus = make_event(seats=36, category="bus")

    assert book(client, user_headers, bus.id, ["17"]).json()["seat_labels"] == ["17"]


def test_an_idempotent_repeat_with_the_same_seats_returns_the_same_booking(
    client: TestClient, user_headers: dict, make_event
) -> None:
    event = make_event(seats=24)

    first = book(client, user_headers, event.id, ["A1"], key="pick-1")
    again = book(client, user_headers, event.id, ["A1"], key="pick-1")

    assert again.status_code == 200
    assert again.json()["id"] == first.json()["id"]


def test_sending_both_seats_and_tickets_returns_422(
    client: TestClient, user_headers: dict, make_event
) -> None:
    event = make_event(seats=24)

    response = client.post(
        f"/api/events/{event.id}/book", json={"seats": ["A1"], "tickets": 2}, headers=user_headers
    )

    assert response.status_code == 422


def test_chosen_seats_are_held_while_payment_is_pending(
    pay_client: TestClient, user_headers: dict, make_event
) -> None:
    event = make_event(seats=24)

    response = pay_client.post(
        f"/api/events/{event.id}/book", json={"seats": ["B2", "B3"]}, headers=user_headers
    )

    assert response.json()["status"] == "pending_payment"
    assert response.json()["seat_labels"] == ["B2", "B3"]
