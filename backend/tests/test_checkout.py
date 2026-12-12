"""With Razorpay on, booking holds the seats, commits, and only then creates a payment order."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.bookings.models import Booking
from app.core.db import get_db
from app.events.models import Event
from app.main import create_app
from app.payments.dependencies import get_gateway
from tests.payments.fake_gateway import FakeGateway


@pytest.fixture
def gateway() -> FakeGateway:
    return FakeGateway()


@pytest.fixture
def pay_client(db_session: Session, gateway: FakeGateway) -> Iterator[TestClient]:
    """An API client with payments on, talking to the fake gateway."""
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_gateway] = lambda: gateway
    with TestClient(app) as test_client:
        yield test_client


def book(client: TestClient, headers: dict, event, tickets: int = 2, key: str | None = None):
    extra = {"Idempotency-Key": key} if key else {}
    return client.post(
        f"/api/events/{event.id}/book", json={"tickets": tickets}, headers={**headers, **extra}
    )


def test_booking_holds_the_seats_and_returns_a_payment_order(
    pay_client: TestClient, user_headers: dict, make_event, db_session: Session, gateway
) -> None:
    event = make_event(seats=10, ticket_price=Decimal("499.50"))

    response = book(pay_client, user_headers, event)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending_payment"
    expires = datetime.fromisoformat(body["expires_at"])
    assert timedelta(minutes=9) < expires - datetime.now(UTC) <= timedelta(minutes=10)
    order_id = body["payment"]["order_id"]
    assert body["payment"] == {
        "order_id": order_id,
        "key_id": "rzp_test_fake",
        "amount_paise": 99900,
        "currency": "INR",
    }
    assert gateway.orders[order_id] == {"amount": 99900, "receipt": body["id"]}
    db_session.refresh(event)
    assert event.seats_available == 8


def test_an_order_failure_releases_the_hold_and_returns_503(
    pay_client: TestClient, user_headers: dict, make_event, db_session: Session, gateway
) -> None:
    event = make_event(seats=10)
    gateway.fail_orders = True

    response = book(pay_client, user_headers, event)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PAYMENT_UNAVAILABLE"
    (booking,) = db_session.scalars(select(Booking).where(Booking.event_id == event.id))
    assert booking.status == "expired"
    db_session.refresh(event)
    assert event.seats_available == 10


def test_a_free_listing_is_confirmed_at_once_without_payment(
    pay_client: TestClient, user_headers: dict, make_event, gateway
) -> None:
    event = make_event(ticket_price=Decimal("0"))

    response = book(pay_client, user_headers, event)

    assert response.status_code == 201
    assert response.json()["status"] == "confirmed"
    assert response.json()["payment"] is None
    assert gateway.orders == {}


def test_an_idempotent_retry_returns_the_same_booking_and_the_same_order(
    pay_client: TestClient, user_headers: dict, make_event, gateway
) -> None:
    event = make_event(seats=10)

    first = book(pay_client, user_headers, event, key="retry-1")
    again = book(pay_client, user_headers, event, key="retry-1")

    assert again.status_code == 200
    assert again.json()["id"] == first.json()["id"]
    assert again.json()["payment"] == first.json()["payment"]
    assert len(gateway.orders) == 1


def test_with_payments_off_the_booking_has_no_payment(
    client: TestClient, user_headers: dict, make_event
) -> None:
    response = book(client, user_headers, make_event())

    assert response.json()["status"] == "confirmed"
    assert response.json()["payment"] is None


def test_the_hold_is_committed_before_razorpay_is_called(committed_db, gateway) -> None:
    """While the order call runs, another connection must already see the held booking."""
    from app.bookings.repository import BookingRepository
    from app.bookings.service import BookingService
    from app.events.repository import EventRepository
    from app.payments.checkout import CheckoutService

    with committed_db() as s:
        user = User(name="Asha", email="asha@example.com", password_hash="x")
        event = Event(
            code="HOLD-1",
            name="Show",
            venue="Hall",
            category="movie",
            starts_at=datetime.now(UTC) + timedelta(days=1),
            ticket_price=Decimal("300.00"),
            seats_available=5,
        )
        s.add_all([user, event])
        s.commit()
        user_id, event_id = user.id, event.id

    seen_from_outside = []

    def look_from_another_connection(receipt: str) -> None:
        with committed_db() as other:
            booking = other.scalar(select(Booking).where(Booking.event_id == event_id))
            seats = other.scalar(select(Event.seats_available).where(Event.id == event_id))
            seen_from_outside.append((booking.status if booking else None, seats))

    gateway.on_create_order = look_from_another_connection
    with committed_db() as session:
        checkout = CheckoutService(
            BookingService(EventRepository(session), BookingRepository(session)),
            BookingRepository(session),
            gateway,
            commit=session.commit,
        )
        checkout.book(user_id=user_id, event_id=event_id, tickets=2)

    assert seen_from_outside == [("pending_payment", 3)]
