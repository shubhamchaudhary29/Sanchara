"""Settling payments. No FastAPI or SQL in here."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from app.bookings.models import Booking
from app.bookings.repository import BookingStore
from app.core.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.payments.gateway import PaymentGateway
from app.payments.repository import PaymentStore


def _utc_now() -> datetime:
    return datetime.now(UTC)


class PaymentService:
    def __init__(
        self,
        bookings: BookingStore,
        payments: PaymentStore,
        gateway: PaymentGateway,
        commit: Callable[[], None],
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self.bookings = bookings
        self.payments = payments
        self.gateway = gateway
        self.commit = commit
        self.now = now

    def verify(
        self, *, booking_id: uuid.UUID, user_id: uuid.UUID, payment_id: str, signature: str
    ) -> Booking:
        """Confirm a booking from Razorpay Checkout's success callback."""
        booking = self.bookings.get(booking_id)
        if booking is None:
            raise NotFoundError("Booking not found.")
        if booking.user_id != user_id:
            raise ForbiddenError("You can only pay for your own bookings.")
        order_id = booking.provider_order_id
        # Signed against the order WE stored, never one the browser could choose.
        if order_id is None or not self.gateway.signature_is_valid(order_id, payment_id, signature):
            raise BadRequestError(
                "This payment couldn't be verified. You have not been charged twice; "
                "if money left your account, it will be refunded.",
                code="BAD_SIGNATURE",
            )
        outcome = self.payments.record_captured_payment(
            booking_id, order_id, payment_id, booking.amount_paise, now=self.now()
        )
        if outcome == "refund":
            # Keep the refund before answering with an error (errors roll the request back).
            self.commit()
            raise ConflictError(
                "Your seats were released before the payment arrived, "
                "so the payment will be refunded in full.",
                code="HOLD_EXPIRED",
            )
        return self.bookings.get(booking_id)
