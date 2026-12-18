"""Cancelling a paid booking refunds it in full: decided in the cancel, sent after the commit."""

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.payments.gateway import GatewayRefund
from app.payments.models import Refund
from app.payments.refunds import process_pending_refunds
from tests.test_checkout import book


def paid_booking(client: TestClient, headers: dict, event, gateway) -> tuple[dict, str]:
    """Book and pay. Returns (booking, Razorpay payment id)."""
    booking = book(client, headers, event).json()
    payment_id, signature = gateway.pay(booking["payment"]["order_id"])
    confirmed = client.post(
        f"/api/bookings/{booking['id']}/payment/verify",
        json={"razorpay_payment_id": payment_id, "razorpay_signature": signature},
        headers=headers,
    )
    assert confirmed.json()["status"] == "confirmed"
    return confirmed.json(), payment_id


def cancel(client: TestClient, headers: dict, booking: dict):
    return client.post(f"/api/bookings/{booking['id']}/cancel", headers=headers)


def refunds(db: Session) -> list[Refund]:
    return list(db.scalars(select(Refund)))


def test_cancelling_a_paid_booking_refunds_it_in_full(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    event = make_event(seats=10, ticket_price=Decimal("400.00"))
    booking, payment_id = paid_booking(pay_client, user_headers, event, gateway)

    response = cancel(pay_client, user_headers, booking)

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    (refund,) = refunds(db_session)
    assert (refund.provider_payment_id, refund.amount_paise, refund.status) == (
        payment_id,
        80000,
        "processed",
    )
    assert refund.provider_refund_id == gateway.refunds[payment_id][0].id
    db_session.refresh(event)
    assert event.seats_available == 10


def test_if_razorpay_is_down_the_cancel_still_succeeds_and_the_refund_waits(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    booking, payment_id = paid_booking(pay_client, user_headers, make_event(), gateway)
    gateway.fail_refunds = True

    response = cancel(pay_client, user_headers, booking)

    assert response.status_code == 200
    (refund,) = refunds(db_session)
    assert refund.status == "pending"
    assert gateway.refunds == {}


def test_cancelling_twice_refunds_once(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    booking, payment_id = paid_booking(pay_client, user_headers, make_event(), gateway)

    first = cancel(pay_client, user_headers, booking)
    again = cancel(pay_client, user_headers, booking)

    assert (first.status_code, again.status_code) == (200, 409)
    assert len(refunds(db_session)) == 1
    assert len(gateway.refunds[payment_id]) == 1


def test_a_retry_sends_a_refund_that_failed_earlier(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    booking, payment_id = paid_booking(pay_client, user_headers, make_event(), gateway)
    gateway.fail_refunds = True
    cancel(pay_client, user_headers, booking)
    gateway.fail_refunds = False

    sent = process_pending_refunds(db_session, gateway)

    assert sent == 1
    (refund,) = refunds(db_session)
    assert refund.status == "processed"
    assert len(gateway.refunds[payment_id]) == 1


def test_a_retry_finds_a_refund_razorpay_already_made_and_doesnt_refund_twice(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    booking, payment_id = paid_booking(pay_client, user_headers, make_event(), gateway)
    gateway.fail_refunds = True
    cancel(pay_client, user_headers, booking)
    # The refund call did reach Razorpay, but the answer was lost on the way back.
    gateway.refunds[payment_id] = [
        GatewayRefund("rfnd_lost_reply", booking["amount_paise"], "processed")
    ]
    gateway.fail_refunds = False

    process_pending_refunds(db_session, gateway)

    (refund,) = refunds(db_session)
    assert (refund.status, refund.provider_refund_id) == ("processed", "rfnd_lost_reply")
    assert len(gateway.refunds[payment_id]) == 1


def test_cancelling_a_free_booking_makes_no_refund(
    pay_client: TestClient, user_headers: dict, make_event, db_session: Session
) -> None:
    booking = book(pay_client, user_headers, make_event(ticket_price=Decimal("0"))).json()

    assert cancel(pay_client, user_headers, booking).status_code == 200
    assert db_session.scalar(select(func.count()).select_from(Refund)) == 0


def test_an_unpaid_booking_cant_be_cancelled_and_says_why(
    pay_client: TestClient, user_headers: dict, make_event
) -> None:
    booking = book(pay_client, user_headers, make_event()).json()

    response = cancel(pay_client, user_headers, booking)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PAYMENT_PENDING"


def test_an_expired_booking_cant_be_cancelled_and_says_why(
    pay_client: TestClient, user_headers: dict, make_event, db_session: Session
) -> None:
    from datetime import UTC, datetime, timedelta

    from app.bookings.repository import BookingRepository

    booking = book(pay_client, user_headers, make_event()).json()
    BookingRepository(db_session).expire_holds(now=datetime.now(UTC) + timedelta(minutes=11))

    response = cancel(pay_client, user_headers, booking)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "BOOKING_EXPIRED"
