"""A vendor sees and changes only its own listings. Anyone else's is a 404."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from tests.conftest import route_payload


@pytest.fixture
def two_vendors(client: TestClient, make_vendor):
    """(my headers, my listing, someone else's listing, a platform listing id)."""
    _, mine = make_vendor("verified", categories=["bus", "train"])
    _, theirs = make_vendor("verified", categories=["bus"], name="Other Co")
    my_bus = client.post(
        "/api/vendor/listings", json=route_payload("bus", code="MINE-1"), headers=mine
    ).json()
    their_bus = client.post(
        "/api/vendor/listings", json=route_payload("bus", code="THEIRS-1"), headers=theirs
    ).json()
    return mine, my_bus, their_bus


def test_the_list_has_only_my_listings(client: TestClient, two_vendors, make_event) -> None:
    mine, my_bus, _ = two_vendors
    make_event(name="Platform show")

    response = client.get("/api/vendor/listings", headers=mine)

    assert response.status_code == 200
    assert [e["id"] for e in response.json()["items"]] == [my_bus["id"]]


def test_i_can_edit_and_add_seats_to_my_listing(client: TestClient, two_vendors) -> None:
    mine, my_bus, _ = two_vendors

    edited = client.put(
        f"/api/vendor/listings/{my_bus['id']}", json={"ticket_price": "750.00"}, headers=mine
    )
    more = client.post(
        f"/api/vendor/listings/{my_bus['id']}/add-seats", json={"seats": 20}, headers=mine
    )

    assert edited.status_code == 200
    assert edited.json()["ticket_price"] == "750.00"
    assert more.json()["seats_available"] == my_bus["seats_available"] + 20


@pytest.mark.parametrize("action", ["edit", "add-seats", "delete"])
def test_someone_elses_listing_is_404_and_unchanged(
    client: TestClient, two_vendors, admin_headers: dict, action: str
) -> None:
    mine, _, their_bus = two_vendors
    url = f"/api/vendor/listings/{their_bus['id']}"

    if action == "edit":
        response = client.put(url, json={"name": "Hijacked"}, headers=mine)
    elif action == "add-seats":
        response = client.post(f"{url}/add-seats", json={"seats": 5}, headers=mine)
    else:
        response = client.delete(url, headers=mine)

    assert response.status_code == 404
    after = client.get("/api/events/search?q=Mumbai", headers=admin_headers).json()["items"]
    theirs_now = next(e for e in after if e["id"] == their_bus["id"])
    assert theirs_now["name"] == their_bus["name"]
    assert theirs_now["seats_available"] == their_bus["seats_available"]


def test_a_platform_listing_is_404_for_a_vendor(
    client: TestClient, two_vendors, make_event
) -> None:
    mine, _, _ = two_vendors
    platform = make_event(category="bus")

    response = client.put(
        f"/api/vendor/listings/{platform.id}", json={"name": "Mine now"}, headers=mine
    )

    assert response.status_code == 404


def test_changing_to_a_category_i_wasnt_approved_for_returns_422(
    client: TestClient, two_vendors
) -> None:
    mine, my_bus, _ = two_vendors

    response = client.put(
        f"/api/vendor/listings/{my_bus['id']}", json={"category": "flight"}, headers=mine
    )

    assert response.status_code == 422


def test_deleting_a_listing_with_bookings_returns_409(
    client: TestClient, two_vendors, db_session: Session, make_user
) -> None:
    mine, my_bus, _ = two_vendors
    buyer, _ = make_user()
    db_session.add(
        Booking(
            user_id=buyer.id,
            event_id=my_bus["id"],
            tickets=1,
            unit_price=Decimal("2500.00"),
            total_price=Decimal("2500.00"),
        )
    )
    db_session.flush()

    response = client.delete(f"/api/vendor/listings/{my_bus['id']}", headers=mine)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_HAS_BOOKINGS"


def test_i_can_delete_my_unbooked_listing(client: TestClient, two_vendors) -> None:
    mine, my_bus, _ = two_vendors

    assert client.delete(f"/api/vendor/listings/{my_bus['id']}", headers=mine).status_code == 204
    assert client.get("/api/vendor/listings", headers=mine).json()["items"] == []
