"""All SQL for payments and refunds."""

import uuid
from datetime import datetime, timedelta
from typing import Literal, Protocol

from sqlalchemy import and_, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.events.models import Event
from app.payments.models import Payment, Refund

Outcome = Literal["confirmed", "already", "refund"]


class PaymentStore(Protocol):
    def record_captured_payment(
        self,
        booking_id: uuid.UUID,
        order_id: str,
        payment_id: str,
        amount_paise: int,
        *,
        now: datetime,
    ) -> Outcome: ...
    def queue_refund(self, booking_id: uuid.UUID, payment_id: str, amount_paise: int) -> None: ...
    def unrefunded_payments(self, booking_id: uuid.UUID) -> list[Payment]: ...
    def pending_refunds(
        self, *, booking_id: uuid.UUID | None = None, limit: int = 100
    ) -> list[Refund]: ...
    def mark_refund_processed(self, refund_id: uuid.UUID, provider_refund_id: str) -> None: ...


class PaymentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def record_captured_payment(
        self,
        booking_id: uuid.UUID,
        order_id: str,
        payment_id: str,
        amount_paise: int,
        *,
        now: datetime,
    ) -> Outcome:
        """Record a captured payment and settle its booking, in the caller's transaction.

        - The payment row is inserted once, however many times it's reported.
        - The booking is confirmed only if it is still pending on this order and the event
          hasn't started: one guarded UPDATE, so it can't race the sweeper or a cancel.
        - Otherwise the money is owed back: a pending refund for this payment, same transaction.
        """
        inserted = self.session.scalar(
            insert(Payment)
            .values(
                id=uuid.uuid4(),
                booking_id=booking_id,
                provider_payment_id=payment_id,
                amount_paise=amount_paise,
                status="captured",
            )
            .on_conflict_do_nothing(index_elements=["provider_payment_id"])
            .returning(Payment.id)
        )
        if inserted is None:
            return self._earlier_outcome(payment_id)
        confirmed = self.session.scalar(
            update(Booking)
            .where(
                Booking.id == booking_id,
                Booking.status == "pending_payment",
                Booking.provider_order_id == order_id,
                Booking.event_id == Event.id,
                Event.starts_at > now,
            )
            .values(status="confirmed", expires_at=None)
            .returning(Booking.id)
            .execution_options(synchronize_session=False)
        )
        if confirmed is None:
            self.queue_refund(booking_id, payment_id, amount_paise)
        self.session.expire_all()
        return "confirmed" if confirmed else "refund"

    def queue_refund(self, booking_id: uuid.UUID, payment_id: str, amount_paise: int) -> None:
        self.session.execute(
            insert(Refund)
            .values(
                id=uuid.uuid4(),
                booking_id=booking_id,
                provider_payment_id=payment_id,
                amount_paise=amount_paise,
                status="pending",
            )
            .on_conflict_do_nothing(index_elements=["provider_payment_id"])
        )

    def _earlier_outcome(self, payment_id: str) -> Outcome:
        refunded = self.session.scalar(
            select(Refund.id).where(Refund.provider_payment_id == payment_id)
        )
        return "refund" if refunded else "already"

    def unrefunded_payments(self, booking_id: uuid.UUID) -> list[Payment]:
        """Captured payments for this booking that no refund covers yet."""
        refunded = select(Refund.provider_payment_id).where(Refund.booking_id == booking_id)
        return list(
            self.session.scalars(
                select(Payment).where(
                    Payment.booking_id == booking_id,
                    Payment.provider_payment_id.not_in(refunded),
                )
            )
        )

    def pending_refunds(
        self, *, booking_id: uuid.UUID | None = None, limit: int = 100
    ) -> list[Refund]:
        query = select(Refund).where(Refund.status == "pending").order_by(Refund.created_at)
        if booking_id is not None:
            query = query.where(Refund.booking_id == booking_id)
        return list(self.session.scalars(query.limit(limit)))

    def mark_refund_processed(self, refund_id: uuid.UUID, provider_refund_id: str) -> None:
        self.session.execute(
            update(Refund)
            .where(Refund.id == refund_id, Refund.status == "pending")
            .values(status="processed", provider_refund_id=provider_refund_id)
            .execution_options(synchronize_session=False)
        )
        self.session.expire_all()

    def orders_to_reconcile(self, *, now: datetime, window: timedelta) -> list[Booking]:
        """Bookings whose Razorpay order might hold a payment we haven't recorded: every
        pending one, plus expired or cancelled ones from the window that have no payment
        recorded yet (Razorpay orders never expire, so money can arrive late)."""
        recorded = select(Payment.booking_id)
        return list(
            self.session.scalars(
                select(Booking).where(
                    Booking.provider_order_id.is_not(None),
                    or_(
                        Booking.status == "pending_payment",
                        and_(
                            Booking.status.in_(("expired", "cancelled")),
                            Booking.booked_at > now - window,
                            Booking.id.not_in(recorded),
                        ),
                    ),
                )
            )
        )

    def is_recorded(self, payment_id: str) -> bool:
        return (
            self.session.scalar(select(Payment.id).where(Payment.provider_payment_id == payment_id))
            is not None
        )

    def refunds_by_booking(self, booking_ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[str, int]]:
        """(status, total paise) of the refunds for each booking; "pending" while any is."""
        out: dict[uuid.UUID, tuple[str, int]] = {}
        for refund in self.session.scalars(
            select(Refund).where(Refund.booking_id.in_(booking_ids))
        ):
            status, amount = out.get(refund.booking_id, ("processed", 0))
            if refund.status == "pending":
                status = "pending"
            out[refund.booking_id] = (status, amount + refund.amount_paise)
        return out
