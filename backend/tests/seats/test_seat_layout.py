"""GET /api/events/{id}/seats: the layout the seat map draws, and which seats are taken."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.events.models import Event
from app.vendors.models import Vendor
from tests.conftest import route_payload


def layout(client: TestClient, headers: dict, event_id):
    return client.get(f"/api/events/{event_id}/seats", headers=headers)


def test_the_layout_has_rows_columns_and_every_seat(
    client: TestClient, user_headers: dict, make_event
) -> None:
    event = make_event(seats=15)

    body = layout(client, user_headers, event.id).json()

    assert (body["scheme"], body["rows"], body["columns"]) == ("movie", 2, 12)
    assert body["aisles_after"] == [6]
    assert body["picks"] == "customer"
    assert [s["label"] for s in body["seats"]][:3] == ["A1", "A2", "A3"]
    assert body["seats"][-1] == {"label": "B3", "row": 1, "col": 2, "taken": False}
    assert len(body["seats"]) == 15


def test_sold_seats_and_unpaid_holds_both_show_as_taken(
    client: TestClient, pay_client: TestClient, user_headers: dict, make_user, make_event
) -> None:
    event = make_event(seats=24)
    _, other = make_user()
    client.post(f"/api/events/{event.id}/book", json={"seats": ["A1"]}, headers=user_headers)
    pay_client.post(f"/api/events/{event.id}/book", json={"seats": ["B2"]}, headers=other)

    seats = layout(client, user_headers, event.id).json()["seats"]

    assert sorted(s["label"] for s in seats if s["taken"]) == ["A1", "B2"]


def test_trains_and_flights_say_the_server_picks(
    client: TestClient, user_headers: dict, make_event
) -> None:
    flight = make_event(seats=12, category="flight")

    body = layout(client, user_headers, flight.id).json()

    assert (body["picks"], body["columns"], body["seats"][0]["label"]) == ("server", 6, "1A")


def test_a_deleted_listing_has_no_layout(
    client: TestClient, user_headers: dict, make_event, db_session: Session
) -> None:
    event = make_event()
    db_session.execute(
        update(Event).where(Event.id == event.id).values(deleted_at=datetime.now(UTC))
    )

    assert layout(client, user_headers, event.id).status_code == 404


def test_a_suspended_vendors_listing_has_no_layout(
    client: TestClient, user_headers: dict, make_vendor, db_session: Session
) -> None:
    vendor, headers = make_vendor("verified", categories=["bus"])
    bus = client.post(
        "/api/vendor/listings", json=route_payload("bus", code="LAY-1"), headers=headers
    ).json()
    db_session.execute(update(Vendor).where(Vendor.id == vendor.id).values(status="suspended"))

    assert layout(client, user_headers, bus["id"]).status_code == 404


def test_the_layout_never_says_who_holds_a_seat(
    client: TestClient, user_headers: dict, make_user, make_event
) -> None:
    event = make_event(seats=12)
    buyer, buyer_headers = make_user()
    client.post(f"/api/events/{event.id}/book", json={"seats": ["A4"]}, headers=buyer_headers)

    text = layout(client, user_headers, event.id).text

    assert buyer.email not in text and str(buyer.id) not in text and "booking" not in text
