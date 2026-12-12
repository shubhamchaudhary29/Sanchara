"""Vendors see what they sold (totals only, no buyer details); listings say who sells them."""

from datetime import UTC, datetime
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.events.models import Event
from app.vendors.models import Vendor
from tests.conftest import route_payload


def sell(db: Session, buyer, listing_id, tickets: int, status: str = "confirmed") -> None:
    db.add(
        Booking(
            user_id=buyer.id,
            event_id=listing_id,
            tickets=tickets,
            unit_price=Decimal("500.00"),
            total_price=Decimal("500.00") * tickets,
            status=status,
        )
    )
    db.flush()


def test_sales_count_only_confirmed_bookings_on_my_listings(
    client: TestClient, make_vendor, make_user, db_session: Session
) -> None:
    _, mine = make_vendor("verified", categories=["bus"])
    _, theirs = make_vendor("verified", categories=["bus"], name="Other Co")
    a = client.post("/api/vendor/listings", json=route_payload("bus", code="S-A"), headers=mine)
    b = client.post("/api/vendor/listings", json=route_payload("bus", code="S-B"), headers=mine)
    other = client.post(
        "/api/vendor/listings", json=route_payload("bus", code="S-X"), headers=theirs
    )
    buyer, _ = make_user()
    sell(db_session, buyer, a.json()["id"], 2)
    sell(db_session, buyer, a.json()["id"], 1)
    sell(db_session, buyer, b.json()["id"], 3, status="cancelled")
    sell(db_session, buyer, b.json()["id"], 1, status="pending_payment")
    sell(db_session, buyer, other.json()["id"], 4)

    response = client.get("/api/vendor/sales", headers=mine)

    assert response.status_code == 200
    sales = response.json()
    by_code = {row["code"]: row for row in sales["items"]}
    assert set(by_code) == {"S-A", "S-B"}
    assert (by_code["S-A"]["bookings"], by_code["S-A"]["tickets"]) == (2, 3)
    assert by_code["S-A"]["revenue"] == "1500.00"
    assert (by_code["S-B"]["bookings"], by_code["S-B"]["revenue"]) == (0, "0.00")
    assert sales["totals"] == {"bookings": 2, "tickets": 3, "revenue": "1500.00"}


def test_sales_include_listings_that_were_deleted_later(
    client: TestClient, make_vendor, make_user, db_session: Session
) -> None:
    _, mine = make_vendor("verified", categories=["bus"])
    listing = client.post(
        "/api/vendor/listings", json=route_payload("bus", code="GONE-1"), headers=mine
    ).json()
    buyer, _ = make_user()
    sell(db_session, buyer, listing["id"], 2, status="cancelled")
    sell(db_session, buyer, listing["id"], 1)
    db_session.execute(
        update(Event).where(Event.id == listing["id"]).values(deleted_at=datetime.now(UTC))
    )

    rows = client.get("/api/vendor/sales", headers=mine).json()["items"]

    assert [(r["code"], r["tickets"], r["deleted"]) for r in rows] == [("GONE-1", 1, True)]


def test_sales_never_show_who_bought(
    client: TestClient, make_vendor, make_user, db_session: Session
) -> None:
    _, mine = make_vendor("verified", categories=["bus"])
    listing = client.post(
        "/api/vendor/listings", json=route_payload("bus", code="P-1"), headers=mine
    ).json()
    buyer, _ = make_user()
    sell(db_session, buyer, listing["id"], 1)

    text = client.get("/api/vendor/sales", headers=mine).text

    assert buyer.email not in text
    assert buyer.name not in text
    assert str(buyer.id) not in text


def test_a_suspended_vendor_can_still_read_its_sales_but_a_pending_one_cant(
    client: TestClient, make_vendor, db_session: Session
) -> None:
    suspended, s_headers = make_vendor("verified", categories=["bus"])
    db_session.execute(update(Vendor).where(Vendor.id == suspended.id).values(status="suspended"))
    _, p_headers = make_vendor("pending", categories=["bus"], name="New Co")

    assert client.get("/api/vendor/sales", headers=s_headers).status_code == 200
    assert client.get("/api/vendor/sales", headers=p_headers).status_code == 403


def test_a_vendor_listing_says_who_sells_it(
    client: TestClient, make_vendor, user_headers: dict, make_event
) -> None:
    _, mine = make_vendor("verified", categories=["bus"], name="Shree Travels")
    listing = client.post(
        "/api/vendor/listings", json=route_payload("bus", code="BY-1"), headers=mine
    ).json()
    platform = make_event(category="movie")

    items = {e["id"]: e for e in client.get("/api/events", headers=user_headers).json()["items"]}

    assert items[listing["id"]]["vendor"] == {"business_name": "Shree Travels"}
    assert items[str(platform.id)]["vendor"] is None
