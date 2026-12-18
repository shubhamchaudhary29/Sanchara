"""v2 categories: movie, train, bus, flight. Transport listings carry a route."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tests.conftest import event_payload, route_payload


def test_admin_creates_a_train_with_its_route(client: TestClient, admin_headers: dict) -> None:
    response = client.post("/api/events", json=route_payload("train"), headers=admin_headers)

    assert response.status_code == 201
    train = response.json()
    assert train["category"] == "train"
    assert train["origin"] == "New Delhi"
    assert train["destination"] == "Mumbai Central"
    assert train["arrives_at"]
    assert train["operator"] == "Indian Railways"
    assert train["source"] == "manual"


def test_a_movie_has_no_route(client: TestClient, admin_headers: dict) -> None:
    response = client.post("/api/events", json=event_payload(), headers=admin_headers)

    assert response.status_code == 201
    movie = response.json()
    assert movie["category"] == "movie"
    assert movie["origin"] is None
    assert movie["destination"] is None
    assert movie["arrives_at"] is None


@pytest.mark.parametrize("category", ["train", "bus", "flight"])
def test_transport_without_destination_returns_422(
    client: TestClient, admin_headers: dict, category: str
) -> None:
    body = route_payload(category)
    del body["destination"]

    response = client.post("/api/events", json=body, headers=admin_headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_arrival_not_after_departure_returns_422(client: TestClient, admin_headers: dict) -> None:
    body = route_payload("bus")
    body["arrives_at"] = body["starts_at"]

    response = client.post("/api/events", json=body, headers=admin_headers)

    assert response.status_code == 422


def test_a_movie_with_a_route_returns_422(client: TestClient, admin_headers: dict) -> None:
    response = client.post(
        "/api/events",
        json=event_payload(origin="Delhi", destination="Agra"),
        headers=admin_headers,
    )

    assert response.status_code == 422


@pytest.mark.parametrize("old_category", ["concert", "conference", "sports", "theatre"])
def test_v1_categories_are_rejected(
    client: TestClient, admin_headers: dict, old_category: str
) -> None:
    response = client.post(
        "/api/events", json=event_payload(category=old_category), headers=admin_headers
    )

    assert response.status_code == 422


def test_a_price_below_one_rupee_returns_422_but_free_is_allowed(
    client: TestClient, admin_headers: dict
) -> None:
    too_small = client.post(
        "/api/events", json=event_payload(ticket_price="0.50"), headers=admin_headers
    )
    free = client.post(
        "/api/events", json=event_payload(code="FREE-1", ticket_price="0"), headers=admin_headers
    )

    assert too_small.status_code == 422
    assert free.status_code == 201


def test_changing_a_movie_into_a_train_without_a_route_returns_422(
    client: TestClient, admin_headers: dict
) -> None:
    movie = client.post("/api/events", json=event_payload(), headers=admin_headers).json()

    response = client.put(
        f"/api/events/{movie['id']}", json={"category": "train"}, headers=admin_headers
    )

    assert response.status_code == 422


def test_a_route_can_be_edited(client: TestClient, admin_headers: dict) -> None:
    bus = client.post("/api/events", json=route_payload("bus"), headers=admin_headers).json()

    response = client.put(
        f"/api/events/{bus['id']}", json={"destination": "Pune"}, headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["destination"] == "Pune"


# The database enforces the same rules, so a bug in the API layer can't store a broken listing.

INSERT = text(
    "INSERT INTO events (id, code, name, venue, category, starts_at, ticket_price, "
    "seats_available, seat_capacity, origin, destination, arrives_at, source, external_id) "
    "VALUES (gen_random_uuid(), :code, 'Listing', 'Somewhere', :category, :starts, :price, 10, 10, "
    ":origin, :destination, :arrives, :source, :external_id)"
)


def insert(db: Session, **overrides) -> None:
    starts = datetime.now(UTC) + timedelta(days=3)
    values = {
        "code": "L-1",
        "category": "train",
        "starts": starts,
        "price": 100,
        "origin": "Delhi",
        "destination": "Agra",
        "arrives": starts + timedelta(hours=3),
        "source": "manual",
        "external_id": None,
    }
    values.update(overrides)
    db.execute(INSERT, values)


def test_database_accepts_a_complete_train(db_session: Session) -> None:
    insert(db_session)


def test_database_rejects_a_train_without_a_route(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        insert(db_session, destination=None)


def test_database_rejects_arrival_before_departure(db_session: Session) -> None:
    starts = datetime.now(UTC) + timedelta(days=3)
    with pytest.raises(IntegrityError):
        insert(db_session, starts=starts, arrives=starts - timedelta(hours=1))


def test_database_rejects_a_movie_with_a_route(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        insert(db_session, category="movie")


def test_database_rejects_a_price_between_zero_and_one(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        insert(db_session, price=0.5)


def test_database_rejects_the_same_external_listing_twice(db_session: Session) -> None:
    insert(db_session, code="A", source="trains_csv", external_id="12951:2026-12-20")

    with pytest.raises(IntegrityError):
        insert(db_session, code="B", source="trains_csv", external_id="12951:2026-12-20")


def test_manual_listings_may_all_have_no_external_id(db_session: Session) -> None:
    insert(db_session, code="A")
    insert(db_session, code="B")


def test_turning_a_trip_into_a_movie_clears_its_route(
    client: TestClient, admin_headers: dict
) -> None:
    bus = client.post("/api/events", json=route_payload("bus"), headers=admin_headers).json()

    response = client.put(
        f"/api/events/{bus['id']}",
        json={
            "category": "movie",
            "origin": None,
            "destination": None,
            "arrives_at": None,
            "operator": None,
        },
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["origin"] is None
    assert response.json()["arrives_at"] is None
