"""Refunds: decided inside a transaction, sent to Razorpay only after it commits.

A refund row is the promise; sending it is best effort and retried by `make sweep`.
No row lock is held while Razorpay is called. Before refunding, Razorpay is asked whether
the payment was already refunded (a reply lost on the way back), so a retry can't pay out twice.
"""

import logging
import uuid
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.bookings.service import BookingService
from app.payments.gateway import GatewayError, PaymentGateway
from app.payments.models import Refund
from app.payments.repository import PaymentRepository, PaymentStore

log = logging.getLogger(__name__)


def send_refund(payments: PaymentStore, gateway: PaymentGateway, refund: Refund) -> bool:
    """Make sure Razorpay has refunded this payment. True once it has."""
    try:
        # Only refunds Razorpay hasn't marked failed count, and they must cover the amount.
        done = [r for r in gateway.list_refunds(refund.provider_payment_id) if r.status != "failed"]
        if done and sum(r.amount_paise for r in done) >= refund.amount_paise:
            refund_id = done[0].id
        else:
            refund_id = gateway.refund(
                payment_id=refund.provider_payment_id, amount_paise=refund.amount_paise
            )
    except GatewayError as exc:
        log.warning("Refund %s for %s not sent yet: %s", refund.id, refund.provider_payment_id, exc)
        return False
    payments.mark_refund_processed(refund.id, refund_id)
    return True


class RefundService:
    def __init__(
        self,
        bookings: BookingService,
        payments: PaymentStore,
        gateway: PaymentGateway,
        commit: Callable[[], None],
    ) -> None:
        self.booking_service = bookings
        self.payments = payments
        self.gateway = gateway
        self.commit = commit

    def cancel(self, *, booking_id: uuid.UUID, user_id: uuid.UUID) -> Booking:
        # One transaction: the booking is cancelled, its seats return, and its refund is owed.
        self.booking_service.cancel(booking_id=booking_id, user_id=user_id)
        for payment in self.payments.unrefunded_payments(booking_id):
            self.payments.queue_refund(
                booking_id, payment.provider_payment_id, payment.amount_paise
            )
        self.commit()
        for refund in self.payments.pending_refunds(booking_id=booking_id):
            send_refund(self.payments, self.gateway, refund)
            self.commit()  # never hold one refund's row lock through the next Razorpay call
        return self.booking_service.bookings.get(booking_id)


def process_pending_refunds(session: Session, gateway: PaymentGateway) -> int:
    """Send every refund still owed. Returns how many went through."""
    payments = PaymentRepository(session)
    sent = 0
    for refund in payments.pending_refunds():
        if send_refund(payments, gateway, refund):
            sent += 1
        session.commit()
    return sent
