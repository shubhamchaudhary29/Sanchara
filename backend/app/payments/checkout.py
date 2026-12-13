"""Booking with payment: hold the seats, commit, then ask Razorpay for an order.

No network call ever runs while the event row is locked: the hold is committed first.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.bookings.models import Booking
from app.bookings.repository import BookingStore
from app.bookings.service import BookingService
from app.core.errors import ServiceUnavailableError
from app.payments.gateway import GatewayError, PaymentGateway

HOLD = timedelta(minutes=10)


@dataclass(frozen=True)
class PaymentDetails:
    """What the browser needs to open Razorpay Checkout."""

    order_id: str
    key_id: str
    amount_paise: int
    currency: str


def _utc_now() -> datetime:
    return datetime.now(UTC)


class CheckoutService:
    def __init__(
        self,
        bookings: BookingService,
        store: BookingStore,
        gateway: PaymentGateway,
        commit: Callable[[], None],
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self.booking_service = bookings
        self.store = store
        self.gateway = gateway
        self.commit = commit
        self.now = now

    def book(
        self,
        *,
        user_id: uuid.UUID,
        event_id: uuid.UUID,
        tickets: int,
        idempotency_key: str | None = None,
        seats: list[str] | None = None,
    ) -> tuple[Booking, bool, PaymentDetails | None]:
        booking, created = self.booking_service.book(
            user_id=user_id,
            event_id=event_id,
            tickets=tickets,
            seats=seats,
            idempotency_key=idempotency_key,
            hold_until=self.now() + HOLD,
        )
        if booking.status != "pending_payment":
            return booking, created, None
        booking_id = booking.id
        if booking.provider_order_id is None:
            # Make the hold durable before the slow, fallible call to Razorpay.
            self.commit()
            amount = booking.amount_paise
            try:
                order_id = self.gateway.create_order(amount_paise=amount, receipt=str(booking_id))
            except GatewayError as exc:
                # Only the request that made the hold may give it up: a retry with the same
                # key may be racing the first request, which could still get its order.
                if created:
                    self.store.expire_hold(booking_id)
                    self.commit()
                raise ServiceUnavailableError(
                    "Payments are unavailable right now, so your seats were released. "
                    "Please try again in a minute.",
                    code="PAYMENT_UNAVAILABLE",
                ) from exc
            self.store.attach_order(booking_id, order_id)
            self.commit()
            booking = self.store.get(booking_id)
        return booking, created, self.payment_details(booking)

    def payment_details(self, booking: Booking) -> PaymentDetails | None:
        if booking.status != "pending_payment" or booking.provider_order_id is None:
            return None
        return PaymentDetails(
            order_id=booking.provider_order_id,
            key_id=self.gateway.key_id,
            amount_paise=booking.amount_paise,
            currency=booking.currency,
        )
