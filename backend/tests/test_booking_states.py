"""v2 booking states, the payments and refunds tables, and the rules that come with them."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.core.config import get_settings
from app.payments.models import Payment, Refund
from tests.test_booking_model import add_booking


def pending(db: Session, user, event, tickets: int = 2) -> Booking:
    booking = add_booking(db, user, event, tickets=tickets, status="pending_payment")
    booking.expires_at = datetime.now(UTC) + timedelta(minutes=10)
    booking.amount_paise = 50000 * tickets
    db.flush()
    return booking


# The database


@pytest.mark.parametrize("status", ["pending_payment", "confirmed", "cancelled", "expired"])
def test_every_v2_status_can_be_stored(
    db_session: Session, make_user, make_event, status: str
) -> None:
    user, _ = make_user()

    booking = add_booking(db_session, user, make_event(), status=status)

    assert booking.status == status
    assert booking.currency == "INR"


def test_database_rejects_more_than_ten_tickets(db_session: Session, make_user, make_event) -> None:
    user, _ = make_user()

    with pytest.raises(IntegrityError):
        add_booking(db_session, user, make_event(), tickets=11)


def test_database_allows_one_unpaid_booking_per_user_per_event(
    db_session: Session, make_user, make_event
) -> None:
    user, _ = make_user()
    event = make_event()
    pending(db_session, user, event)

    with pytest.raises(IntegrityError):
        pending(db_session, user, event)


def test_paid_bookings_for_the_same_event_are_not_limited(
    db_session: Session, make_user, make_event
) -> None:
    user, _ = make_user()
    event = make_event()

    add_booking(db_session, user, event)
    add_booking(db_session, user, event)


def test_one_payment_row_per_razorpay_payment(db_session: Session, make_user, make_event) -> None:
    user, _ = make_user()
    booking = pending(db_session, user, make_event())
    db_session.add(Payment(booking_id=booking.id, provider_payment_id="pay_1", amount_paise=100))
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.add(
            Payment(booking_id=booking.id, provider_payment_id="pay_1", amount_paise=100)
        )
        db_session.flush()


def test_one_refund_per_razorpay_payment(db_session: Session, make_user, make_event) -> None:
    user, _ = make_user()
    booking = add_booking(db_session, user, make_event())
    db_session.add(Refund(booking_id=booking.id, provider_payment_id="pay_1", amount_paise=100))
    # A customer who paid twice for one booking is owed a refund for each payment.
    db_session.add(Refund(booking_id=booking.id, provider_payment_id="pay_2", amount_paise=100))
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.add(Refund(booking_id=booking.id, provider_payment_id="pay_1", amount_paise=100))
        db_session.flush()


# The API, with the default provider "none" (v1 behaviour)


def test_payments_are_off_by_default() -> None:
    assert get_settings().payments_provider == "none"


def test_with_no_provider_a_booking_is_confirmed_at_once_and_records_its_amount(
    client: TestClient, user_headers: dict, make_event
) -> None:
    event = make_event(ticket_price=Decimal("499.50"))

    response = client.post(
        f"/api/events/{event.id}/book", json={"tickets": 2}, headers=user_headers
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "confirmed"
    assert body["amount_paise"] == 99900
    assert body["currency"] == "INR"


def test_more_than_ten_tickets_returns_422(
    client: TestClient, user_headers: dict, make_event
) -> None:
    event = make_event(seats=50)

    response = client.post(
        f"/api/events/{event.id}/book", json={"tickets": 11}, headers=user_headers
    )

    assert response.status_code == 422


def test_booking_again_while_a_payment_is_pending_returns_409_with_the_booking(
    client: TestClient, db_session: Session, make_user, make_event
) -> None:
    user, headers = make_user()
    event = make_event()
    held = pending(db_session, user, event)

    response = client.post(f"/api/events/{event.id}/book", json={"tickets": 1}, headers=headers)

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "PAYMENT_PENDING"
    assert error["details"]["booking_id"] == str(held.id)


def test_a_pending_booking_blocks_deleting_the_event(
    client: TestClient, db_session: Session, admin_headers: dict, make_user, make_event
) -> None:
    user, _ = make_user()
    event = make_event()
    pending(db_session, user, event)

    response = client.delete(f"/api/events/{event.id}", headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_HAS_BOOKINGS"
