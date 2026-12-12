"""make sweep: reconcile payments with Razorpay, expire holds, retry refunds.

This is what catches someone who paid and then closed the tab before verify ran.
"""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.payments.models import Payment, Refund
from app.payments.sweep import sweep
from tests.test_checkout import book

LATER = datetime.now(UTC) + timedelta(minutes=11)


def status_of(db: Session, booking: dict) -> str:
    db.expire_all()
    return db.scalar(select(Booking.status).where(Booking.id == booking["id"]))


def test_a_payment_nobody_verified_confirms_its_booking_while_the_seats_are_held(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    booking = book(pay_client, user_headers, make_event()).json()
    gateway.pay(booking["payment"]["order_id"])  # paid, then the tab was closed

    report = sweep(db_session, gateway, now=datetime.now(UTC))

    assert status_of(db_session, booking) == "confirmed"
    assert report.confirmed == 1


def test_a_payment_that_arrived_after_expiry_is_refunded(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    event = make_event(seats=10)
    booking = book(pay_client, user_headers, event).json()
    sweep(db_session, gateway, now=LATER)  # the hold runs out unpaid
    payment_id, _ = gateway.pay(booking["payment"]["order_id"])  # then the money arrives

    report = sweep(db_session, gateway, now=LATER)

    assert status_of(db_session, booking) == "expired"
    refund = db_session.scalar(select(Refund))
    assert (refund.provider_payment_id, refund.status) == (payment_id, "processed")
    assert report.refunds_owed == 1
    assert report.refunds_sent == 1
    db_session.refresh(event)
    assert event.seats_available == 10


def test_failed_payment_attempts_are_ignored(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    booking = book(pay_client, user_headers, make_event()).json()
    gateway.pay(booking["payment"]["order_id"], status="failed")

    sweep(db_session, gateway, now=datetime.now(UTC))

    assert status_of(db_session, booking) == "pending_payment"
    assert db_session.scalar(select(func.count()).select_from(Payment)) == 0


def test_a_second_run_changes_nothing(
    pay_client: TestClient, user_headers: dict, make_event, gateway, db_session: Session
) -> None:
    paid = book(pay_client, user_headers, make_event()).json()
    late = book(pay_client, user_headers, make_event()).json()
    gateway.pay(paid["payment"]["order_id"])
    sweep(db_session, gateway, now=datetime.now(UTC))
    sweep(db_session, gateway, now=LATER)
    gateway.pay(late["payment"]["order_id"])
    sweep(db_session, gateway, now=LATER)

    again = sweep(db_session, gateway, now=LATER)

    assert (again.confirmed, again.expired, again.refunds_owed, again.refunds_sent) == (0, 0, 0, 0)
    assert db_session.scalar(select(func.count()).select_from(Refund)) == 1
    assert sum(len(r) for r in gateway.refunds.values()) == 1


def test_without_payments_the_sweep_only_expires_holds(
    db_session: Session, make_user, make_event
) -> None:
    from tests.test_hold_expiry import hold

    user, _ = make_user()
    hold(db_session, user, make_event())

    report = sweep(db_session, None, now=datetime.now(UTC))

    assert (report.expired, report.confirmed) == (1, 0)
