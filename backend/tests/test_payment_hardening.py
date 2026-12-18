"""Gaps found by an independent review of the v2 payments code, each pinned by a test."""

import contextlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.bookings.repository import BookingRepository
from app.bookings.service import BookingService
from app.core.errors import ServiceUnavailableError
from app.events.repository import EventRepository
from app.payments.checkout import CheckoutService
from app.payments.gateway import GatewayRefund
from app.payments.models import Payment, Refund
from app.payments.refunds import process_pending_refunds
from app.payments.sweep import sweep
from tests.test_cancel_refund import cancel, paid_booking
from tests.test_checkout import book
from tests.test_hold_expiry import hold


def test_your_own_expired_hold_doesnt_stop_you_booking_again(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    user, headers = make_user()
    event = make_event(seats=10)
    hold(db_session, user, event, expires_in=timedelta(minutes=-30))

    response = client.post(f"/api/events/{event.id}/book", json={"tickets": 1}, headers=headers)

    assert response.status_code == 201


def test_a_refund_razorpay_marked_failed_doesnt_count_as_done(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    booking, payment_id = paid_booking(pay_client, user_headers, make_event(), gateway)
    gateway.fail_refunds = True
    cancel(pay_client, user_headers, booking)
    gateway.refunds[payment_id] = [GatewayRefund("rfnd_failed", 50000, "failed")]
    gateway.fail_refunds = False

    process_pending_refunds(db_session, gateway)

    refund = db_session.scalar(select(Refund))
    assert refund.status == "processed"
    assert refund.provider_refund_id not in (None, "rfnd_failed")


def test_a_late_payment_days_after_booking_is_still_reconciled(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    booking = book(pay_client, user_headers, make_event()).json()
    sweep(db_session, gateway, now=datetime.now(UTC) + timedelta(minutes=11))
    db_session.execute(
        update(Booking)
        .where(Booking.id == booking["id"])
        .values(booked_at=datetime.now(UTC) - timedelta(days=3))
    )
    payment_id, _ = gateway.pay(booking["payment"]["order_id"])

    sweep(db_session, gateway, now=datetime.now(UTC))

    refund = db_session.scalar(select(Refund))
    assert refund is not None and refund.provider_payment_id == payment_id


def test_reconcile_skips_bookings_whose_payment_is_already_recorded(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    booking, _ = paid_booking(pay_client, user_headers, make_event(), gateway)
    gateway.fail_refunds = True
    cancel(pay_client, user_headers, booking)
    gateway.fetched_orders.clear()

    sweep(db_session, gateway, now=datetime.now(UTC))

    assert gateway.fetched_orders == []


def test_a_retry_whose_order_call_fails_leaves_the_first_requests_hold_alone(
    db_session: Session, make_user, make_event, gateway
) -> None:
    user, _ = make_user()
    event = make_event(seats=10, ticket_price=Decimal("300.00"))
    repo = BookingRepository(db_session)
    service = BookingService(EventRepository(db_session), repo)
    # The first request has committed its hold and is still waiting on Razorpay.
    first, _ = service.book(
        user_id=user.id,
        event_id=event.id,
        tickets=2,
        idempotency_key="same-key",
        hold_until=datetime.now(UTC) + timedelta(minutes=10),
    )
    gateway.fail_orders = True
    retry = CheckoutService(service, repo, gateway, commit=db_session.flush)

    with contextlib.suppress(ServiceUnavailableError):
        retry.book(user_id=user.id, event_id=event.id, tickets=2, idempotency_key="same-key")

    db_session.refresh(first)
    assert first.status == "pending_payment"
    db_session.refresh(event)
    assert event.seats_available == 8


def test_verify_refuses_a_payment_that_razorpay_hasnt_captured(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    booking = book(pay_client, user_headers, make_event()).json()
    payment_id, signature = gateway.pay(booking["payment"]["order_id"], status="authorized")

    response = pay_client.post(
        f"/api/bookings/{booking['id']}/payment/verify",
        json={"razorpay_payment_id": payment_id, "razorpay_signature": signature},
        headers=user_headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PAYMENT_NOT_CAPTURED"
    assert db_session.scalar(select(Payment)) is None


def test_a_non_ascii_signature_is_a_400_not_a_crash(
    pay_client: TestClient, user_headers: dict, make_event, gateway
) -> None:
    booking = book(pay_client, user_headers, make_event()).json()
    payment_id, _ = gateway.pay(booking["payment"]["order_id"])

    response = pay_client.post(
        f"/api/bookings/{booking['id']}/payment/verify",
        json={"razorpay_payment_id": payment_id, "razorpay_signature": "sïgnature"},
        headers=user_headers,
    )

    assert response.status_code == 400
