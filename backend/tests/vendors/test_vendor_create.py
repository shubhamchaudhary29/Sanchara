"""A verified vendor creates listings, only in the categories it was approved for."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.events.models import Event
from tests.conftest import event_payload, route_payload


def create(client: TestClient, headers: dict, body: dict):
    return client.post("/api/vendor/listings", json=body, headers=headers)


def test_a_verified_vendor_creates_a_listing_it_owns(
    client: TestClient, make_vendor, db_session: Session
) -> None:
    vendor, headers = make_vendor("verified", categories=["bus"])

    response = create(client, headers, route_payload("bus", code="SHREE-DEL-JAI"))

    assert response.status_code == 201
    listing = db_session.get(Event, response.json()["id"])
    assert listing.vendor_id == vendor.id
    assert (listing.source, listing.external_id) == ("manual", None)


@pytest.mark.parametrize("status", ["pending", "rejected", "suspended"])
def test_only_a_verified_vendor_can_create(client: TestClient, make_vendor, status: str) -> None:
    _, headers = make_vendor(status, categories=["bus"])

    response = create(client, headers, route_payload("bus"))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "VENDOR_NOT_VERIFIED"


def test_someone_who_never_applied_gets_403(client: TestClient, user_headers: dict) -> None:
    response = create(client, user_headers, route_payload("bus"))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "VENDOR_NOT_VERIFIED"


def test_a_category_outside_the_approved_ones_returns_422(client: TestClient, make_vendor) -> None:
    _, headers = make_vendor("verified", categories=["bus"])

    response = create(client, headers, route_payload("flight"))

    assert response.status_code == 422
    assert "flight" in response.json()["error"]["message"]


def test_the_usual_listing_rules_still_apply(client: TestClient, make_vendor) -> None:
    _, headers = make_vendor("verified", categories=["bus", "movie"])
    past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    no_route = route_payload("bus")
    del no_route["destination"]

    assert create(client, headers, event_payload(starts_at=past)).status_code == 422
    assert create(client, headers, no_route).status_code == 422


def test_a_vendor_cant_set_who_owns_the_listing(
    client: TestClient, make_vendor, db_session: Session
) -> None:
    vendor, headers = make_vendor("verified", categories=["movie"])
    other, _ = make_vendor("verified", categories=["movie"], name="Other Co")

    response = create(client, headers, event_payload(vendor_id=str(other.id), source="tmdb"))

    assert response.status_code == 201
    listing = db_session.get(Event, response.json()["id"])
    assert listing.vendor_id == vendor.id
    assert listing.source == "manual"
