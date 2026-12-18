"""A suspended vendor's listings disappear and can't be booked.

People who already booked keep their tickets.
"""

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.events.models import Event
from app.vendors.models import Vendor
from tests.conftest import route_payload


def set_status(db: Session, vendor, status: str) -> None:
    db.execute(update(Vendor).where(Vendor.id == vendor.id).values(status=status))
    db.expire_all()


def vendor_bus(client: TestClient, make_vendor):
    vendor, headers = make_vendor("verified", categories=["bus"])
    bus = client.post(
        "/api/vendor/listings", json=route_payload("bus", code="SUSP-1"), headers=headers
    ).json()
    return vendor, bus


def ids(client: TestClient, headers: dict, path: str) -> list[str]:
    return [e["id"] for e in client.get(path, headers=headers).json()["items"]]


def test_a_suspended_vendors_listings_are_hidden_from_list_and_search(
    client: TestClient, make_vendor, user_headers: dict, db_session: Session
) -> None:
    vendor, bus = vendor_bus(client, make_vendor)
    assert bus["id"] in ids(client, user_headers, "/api/events")

    set_status(db_session, vendor, "suspended")

    assert bus["id"] not in ids(client, user_headers, "/api/events")
    assert bus["id"] not in ids(client, user_headers, "/api/events/search?category=bus")


def test_booking_a_suspended_vendors_listing_by_id_is_404_and_takes_no_seats(
    client: TestClient, make_vendor, user_headers: dict, db_session: Session
) -> None:
    vendor, bus = vendor_bus(client, make_vendor)
    set_status(db_session, vendor, "suspended")

    response = client.post(
        f"/api/events/{bus['id']}/book", json={"tickets": 2}, headers=user_headers
    )

    assert response.status_code == 404
    assert db_session.get(Event, bus["id"]).seats_available == bus["seats_available"]


def test_an_existing_booking_can_still_be_cancelled(
    client: TestClient, make_vendor, user_headers: dict, db_session: Session
) -> None:
    vendor, bus = vendor_bus(client, make_vendor)
    booking = client.post(
        f"/api/events/{bus['id']}/book", json={"tickets": 2}, headers=user_headers
    ).json()
    set_status(db_session, vendor, "suspended")

    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)

    assert response.status_code == 200
    assert db_session.get(Event, bus["id"]).seats_available == bus["seats_available"]


def test_reinstating_the_vendor_shows_its_listings_again(
    client: TestClient, make_vendor, user_headers: dict, db_session: Session
) -> None:
    vendor, bus = vendor_bus(client, make_vendor)
    set_status(db_session, vendor, "suspended")
    set_status(db_session, vendor, "verified")

    assert bus["id"] in ids(client, user_headers, "/api/events")
    booked = client.post(f"/api/events/{bus['id']}/book", json={"tickets": 1}, headers=user_headers)
    assert booked.status_code == 201


def test_platform_listings_are_unaffected(
    client: TestClient, make_event, user_headers: dict
) -> None:
    platform = make_event(category="movie")

    assert str(platform.id) in ids(client, user_headers, "/api/events")
