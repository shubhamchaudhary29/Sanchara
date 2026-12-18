"""Seat capacity and per-seat rows: the database guarantees, and seats assigned by count."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def book(client: TestClient, headers: dict, event_id, tickets: int):
    return client.post(f"/api/events/{event_id}/book", json={"tickets": tickets}, headers=headers)


def test_a_new_listing_starts_with_capacity_equal_to_its_seats(make_event) -> None:
    event = make_event(seats=40)

    assert event.seat_capacity == 40


def test_database_refuses_more_seats_left_than_capacity(db_session: Session, make_event) -> None:
    event = make_event(seats=5)

    with pytest.raises(IntegrityError):
        db_session.execute(
            text("UPDATE events SET seats_available = 6 WHERE id = :id"), {"id": event.id}
        )


def test_database_refuses_the_same_seat_twice(
    client: TestClient, user_headers: dict, make_event, db_session: Session
) -> None:
    event = make_event(seats=10)
    booking = book(client, user_headers, event.id, 1).json()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO booking_seats (event_id, seat_label, booking_id) VALUES (:e, 'A1', :b)"
            ),
            {"e": event.id, "b": booking["id"]},
        )


def test_booking_by_count_gets_the_lowest_free_seats(
    client: TestClient, user_headers: dict, make_user, make_event
) -> None:
    event = make_event(seats=20)
    _, other = make_user()

    first = book(client, user_headers, event.id, 2).json()
    second = book(client, other, event.id, 1).json()

    assert first["seat_labels"] == ["A1", "A2"]
    assert second["seat_labels"] == ["A3"]


@pytest.mark.parametrize(
    ("category", "expected"), [("flight", ["1A", "1B"]), ("train", ["1", "2"]), ("bus", ["1", "2"])]
)
def test_each_category_labels_seats_its_own_way(
    client: TestClient, user_headers: dict, make_event, category: str, expected: list[str]
) -> None:
    event = make_event(seats=30, category=category)

    assert book(client, user_headers, event.id, 2).json()["seat_labels"] == expected


def test_adding_seats_raises_capacity_too(
    client: TestClient, admin_headers: dict, make_event, db_session: Session
) -> None:
    event = make_event(seats=10)

    client.post(f"/api/events/{event.id}/add-seats", json={"seats": 5}, headers=admin_headers)

    db_session.refresh(event)
    assert (event.seats_available, event.seat_capacity) == (15, 15)
