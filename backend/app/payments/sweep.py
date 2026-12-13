"""Payment housekeeping. Usage: python -m app.payments.sweep (or make sweep)

1. Reconcile: ask Razorpay about every open or recent order, and record captured payments
   nobody verified (someone paid, then closed the tab). Pending holds get confirmed; late
   money on expired or cancelled bookings gets a refund.
2. Expire unpaid holds whose 10 minutes are up, and put their seats back on sale.
3. Send refunds that are still owed.

Safe to run as often as you like, and from several places at once. Run it every minute or so
when payments are on.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session, sessionmaker

from app.bookings.repository import BookingRepository
from app.core.db import get_engine
from app.core.ratelimit import forget_old_windows
from app.payments.dependencies import get_gateway
from app.payments.gateway import GatewayError, PaymentGateway
from app.payments.refunds import process_pending_refunds
from app.payments.repository import PaymentRepository

# Expired or cancelled orders are checked for late money for this long after booking.
RECONCILE_WINDOW = timedelta(days=7)


@dataclass
class SweepReport:
    confirmed: int = 0
    refunds_owed: int = 0
    expired: int = 0
    refunds_sent: int = 0

    def __str__(self) -> str:
        return (
            f"Confirmed {self.confirmed} paid bookings nobody had verified, "
            f"owed {self.refunds_owed} new refunds, expired {self.expired} unpaid holds, "
            f"sent {self.refunds_sent} refunds."
        )


def reconcile(session: Session, gateway: PaymentGateway, now: datetime, report: SweepReport):
    payments = PaymentRepository(session)
    for booking in payments.orders_to_reconcile(now=now, window=RECONCILE_WINDOW):
        booking_id, order_id = booking.id, booking.provider_order_id
        try:
            # Outside any lock: only the short record step below touches rows.
            found = gateway.fetch_order_payments(order_id)
        except GatewayError:
            continue  # try again on the next sweep
        for payment in found:
            if payment.status != "captured" or payments.is_recorded(payment.id):
                continue
            outcome = payments.record_captured_payment(
                booking_id, order_id, payment.id, payment.amount_paise, now=now
            )
            session.commit()
            if outcome == "confirmed":
                report.confirmed += 1
            elif outcome == "refund":
                report.refunds_owed += 1


def expire_all_due_holds(session: Session, now: datetime) -> int:
    total = 0
    while expired := BookingRepository(session).expire_holds(now=now):
        session.commit()
        total += expired
    return total


def sweep(session: Session, gateway: PaymentGateway | None, now: datetime) -> SweepReport:
    report = SweepReport()
    if gateway is not None:
        reconcile(session, gateway, now, report)
    report.expired = expire_all_due_holds(session, now)
    if gateway is not None:
        report.refunds_sent = process_pending_refunds(session, gateway)
    return report


def email_tickets(session: Session, now: datetime) -> int:
    """Retry ticket emails that never went out (runs with or without payments)."""
    from app.bookings.confirmation import (
        ConfirmationMailer,
        ConfirmationRepository,
        send_due_confirmations,
    )
    from app.email.factory import build_mailer
    from app.email.sender import EmailSendFailed

    repo = ConfirmationRepository(session)
    try:
        mailer = ConfirmationMailer(repo, build_mailer(session), commit=session.commit)
    except EmailSendFailed:
        return 0  # email isn't set up; nothing to retry with
    return send_due_confirmations(mailer, repo, now=now)


def main() -> None:
    with sessionmaker(bind=get_engine())() as session:
        now = datetime.now(UTC)
        report = sweep(session, get_gateway(), now)
        forget_old_windows(session, now=now)
        session.commit()
        print(report, f"Emailed {email_tickets(session, now)} tickets.")


if __name__ == "__main__":
    main()
