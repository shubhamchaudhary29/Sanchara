"""GET /api/bookings/me carries what the UI needs to resume a payment or show a refund."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.bookings.repository import BookingRepository
from tests.test_cancel_refund import cancel, paid_booking
from tests.test_checkout import book


def mine(client: TestClient, headers: dict) -> dict:
    return {b["id"]: b for b in client.get("/api/bookings/me", headers=headers).json()["items"]}


def test_an_unpaid_booking_carries_its_order_so_payment_can_be_resumed(
    pay_client: TestClient, user_headers: dict, make_event
) -> None:
    booking = book(pay_client, user_headers, make_event()).json()

    listed = mine(pay_client, user_headers)[booking["id"]]

    assert listed["status"] == "pending_payment"
    assert listed["expires_at"] == booking["expires_at"]
    assert listed["payment"] == booking["payment"]
    assert listed["refund"] is None


def test_a_cancelled_paid_booking_shows_its_refund(
    pay_client: TestClient, user_headers: dict, make_event, gateway
) -> None:
    booking, _ = paid_booking(pay_client, user_headers, make_event(), gateway)
    gateway.fail_refunds = True
    cancel(pay_client, user_headers, booking)

    listed = mine(pay_client, user_headers)[booking["id"]]

    assert listed["status"] == "cancelled"
    assert listed["payment"] is None
    assert listed["refund"] == {"status": "pending", "amount_paise": booking["amount_paise"]}


def test_an_expired_booking_has_nothing_to_pay(
    pay_client: TestClient, user_headers: dict, make_event, db_session: Session
) -> None:
    booking = book(pay_client, user_headers, make_event()).json()
    BookingRepository(db_session).expire_holds(now=datetime.now(UTC) + timedelta(minutes=11))

    listed = mine(pay_client, user_headers)[booking["id"]]

    assert (listed["status"], listed["payment"], listed["refund"]) == ("expired", None, None)
