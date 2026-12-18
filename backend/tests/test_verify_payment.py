"""POST /api/bookings/{id}/payment/verify.

A genuine payment confirms its hold; a payment that can't confirm its booking is refunded.
"""

import threading
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.bookings.models import Booking
from app.bookings.repository import BookingRepository
from app.events.models import Event
from app.payments.models import Payment, Refund
from app.payments.repository import PaymentRepository
from tests.test_checkout import book


@pytest.fixture
def held(pay_client: TestClient, make_user, make_event):
    """A user with a pending booking for 2 tickets on an event with 10 seats."""
    user, headers = make_user()
    event = make_event(seats=10, ticket_price=Decimal("250.00"))
    booking = book(pay_client, headers, event).json()
    return headers, event, booking


def verify(client: TestClient, headers: dict, booking: dict, payment_id: str, signature: str):
    return client.post(
        f"/api/bookings/{booking['id']}/payment/verify",
        json={"razorpay_payment_id": payment_id, "razorpay_signature": signature},
        headers=headers,
    )


def count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_a_genuine_payment_confirms_the_booking(
    pay_client: TestClient, held, gateway, db_session: Session
) -> None:
    headers, event, booking = held
    payment_id, signature = gateway.pay(booking["payment"]["order_id"])

    response = verify(pay_client, headers, booking, payment_id, signature)

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"
    assert response.json()["payment"] is None
    payment = db_session.scalar(select(Payment))
    assert payment.provider_payment_id == payment_id
    assert payment.amount_paise == 50000
    db_session.refresh(event)
    assert event.seats_available == 8


def test_a_bad_signature_returns_400_and_changes_nothing(
    pay_client: TestClient, held, gateway, db_session: Session
) -> None:
    headers, _, booking = held
    payment_id, _ = gateway.pay(booking["payment"]["order_id"])

    response = verify(pay_client, headers, booking, payment_id, "0" * 64)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "BAD_SIGNATURE"
    assert count(db_session, Payment) == 0
    assert db_session.get(Booking, uuid.UUID(booking["id"])).status == "pending_payment"


def test_a_signature_for_another_order_is_refused(
    pay_client: TestClient, held, gateway, make_event
) -> None:
    headers, _, booking = held
    other = book(pay_client, headers, make_event(seats=5)).json()
    payment_id, signature = gateway.pay(other["payment"]["order_id"])

    response = verify(pay_client, headers, booking, payment_id, signature)

    assert response.status_code == 400


def test_verifying_twice_is_harmless(
    pay_client: TestClient, held, gateway, db_session: Session
) -> None:
    headers, _, booking = held
    payment_id, signature = gateway.pay(booking["payment"]["order_id"])

    first = verify(pay_client, headers, booking, payment_id, signature)
    again = verify(pay_client, headers, booking, payment_id, signature)

    assert (first.status_code, again.status_code) == (200, 200)
    assert again.json()["status"] == "confirmed"
    assert count(db_session, Payment) == 1


def test_paying_after_the_hold_expired_returns_409_and_queues_a_refund(
    pay_client: TestClient, held, gateway, db_session: Session
) -> None:
    headers, event, booking = held
    payment_id, signature = gateway.pay(booking["payment"]["order_id"])
    BookingRepository(db_session).expire_holds(now=datetime.now(UTC) + timedelta(minutes=11))

    response = verify(pay_client, headers, booking, payment_id, signature)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "HOLD_EXPIRED"
    refund = db_session.scalar(select(Refund))
    assert (refund.provider_payment_id, refund.amount_paise, refund.status) == (
        payment_id,
        50000,
        "pending",
    )
    db_session.refresh(event)
    assert event.seats_available == 10


def test_only_the_booker_can_verify(
    pay_client: TestClient, held, gateway, user_headers: dict
) -> None:
    _, _, booking = held
    payment_id, signature = gateway.pay(booking["payment"]["order_id"])

    response = verify(pay_client, user_headers, booking, payment_id, signature)

    assert response.status_code == 404  # same as a booking that doesn't exist


def test_a_second_payment_on_a_paid_booking_is_refunded_without_touching_the_first(
    db_session: Session, make_user, make_event
) -> None:
    user, _ = make_user()
    event = make_event()
    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=1,
        unit_price=Decimal("500.00"),
        total_price=Decimal("500.00"),
        amount_paise=50000,
        status="pending_payment",
        expires_at=datetime.now(UTC) + timedelta(minutes=5),
        provider_order_id="order_x",
    )
    db_session.add(booking)
    db_session.flush()
    repo = PaymentRepository(db_session)
    now = datetime.now(UTC)

    first = repo.record_captured_payment(booking.id, "order_x", "pay_a", 50000, now=now)
    second = repo.record_captured_payment(booking.id, "order_x", "pay_b", 50000, now=now)

    assert (first, second) == ("confirmed", "refund")
    refunds = db_session.scalars(select(Refund)).all()
    assert [r.provider_payment_id for r in refunds] == ["pay_b"]


def race_payment_against_sweeper(committed_db, attempt: int) -> tuple[str, int, int]:
    """One pending hold, just expired; a payment and a sweep hit it at the same instant."""
    with committed_db() as s:
        user = User(name="R", email=f"r{attempt}-{uuid.uuid4().hex[:6]}@x.com", password_hash="x")
        event = Event(
            code=f"RACE-{uuid.uuid4().hex[:6]}",
            name="Race",
            venue="Hall",
            category="movie",
            starts_at=datetime.now(UTC) + timedelta(days=1),
            ticket_price=Decimal("100.00"),
            seats_available=8,
        )
        s.add_all([user, event])
        s.flush()
        booking = Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=2,
            unit_price=Decimal("100.00"),
            total_price=Decimal("200.00"),
            amount_paise=20000,
            status="pending_payment",
            expires_at=datetime.now(UTC) - timedelta(seconds=1),
            provider_order_id=f"order_{attempt}_{uuid.uuid4().hex[:6]}",
        )
        s.add(booking)
        s.commit()
        booking_id, event_id, order_id = booking.id, event.id, booking.provider_order_id

    start = threading.Barrier(2)

    def pay() -> None:
        with committed_db() as session:
            start.wait()
            PaymentRepository(session).record_captured_payment(
                booking_id, order_id, f"pay_{order_id}", 20000, now=datetime.now(UTC)
            )
            session.commit()

    def sweep() -> None:
        with committed_db() as session:
            start.wait()
            BookingRepository(session).expire_holds(now=datetime.now(UTC))
            session.commit()

    threads = [threading.Thread(target=pay), threading.Thread(target=sweep)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    with committed_db() as s:
        status = s.scalar(select(Booking.status).where(Booking.id == booking_id))
        seats = s.scalar(select(Event.seats_available).where(Event.id == event_id))
        refunds = s.scalar(
            select(func.count()).select_from(Refund).where(Refund.booking_id == booking_id)
        )
    return status, seats, refunds


def test_a_payment_racing_the_sweeper_has_exactly_one_outcome(committed_db) -> None:
    """Whoever gets the row first wins; seats, booking and refunds must always agree."""
    for attempt in range(15):
        status, seats, refunds = race_payment_against_sweeper(committed_db, attempt)
        if status == "confirmed":
            assert (seats, refunds) == (8, 0), attempt
        else:
            assert (status, seats, refunds) == ("expired", 10, 1), attempt
