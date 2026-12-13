"""The ticket email, sent once a booking is confirmed.

At-least-once: a sender claims the booking (a 10-minute lease), sends, then stamps it sent. A crash
or a failed send leaves it for the sweep. Never sent for a booking that isn't confirmed.
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Protocol
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.db import get_engine
from app.email.sender import EmailMessage, EmailSendFailed, mask_email

log = logging.getLogger("sanchara.email")

LEASE = timedelta(minutes=10)
SWEEP_BATCH = 50
IST = ZoneInfo("Asia/Kolkata")
WORDS = {"movie": "show", "train": "train", "bus": "bus", "flight": "flight"}


@dataclass(frozen=True)
class Ticket:
    booking_id: uuid.UUID
    email: str
    user_name: str
    event_name: str
    venue: str
    category: str
    starts_at: datetime
    origin: str | None
    destination: str | None
    tickets: int
    seat_labels: list[str] | None
    total: Decimal


class ConfirmationStore(Protocol):
    def claim(self, booking_id: uuid.UUID, now: datetime) -> Ticket | None: ...
    def release(self, booking_id: uuid.UUID) -> None: ...
    def mark_sent(self, booking_id: uuid.UUID, now: datetime) -> None: ...
    def due(self, now: datetime, limit: int) -> list[uuid.UUID]: ...


class ConfirmationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def claim(self, booking_id: uuid.UUID, now: datetime) -> Ticket | None:
        """Take the lease in one statement, so two senders can't both mail the same ticket."""
        row = self.session.execute(
            text(
                "UPDATE bookings SET confirmation_claimed_at = :now "
                "WHERE id = :id AND status = 'confirmed' AND confirmation_sent_at IS NULL "
                "  AND (confirmation_claimed_at IS NULL OR confirmation_claimed_at < :stale) "
                "RETURNING id"
            ),
            {"id": booking_id, "now": now, "stale": now - LEASE},
        ).first()
        if row is None:
            return None
        t = self.session.execute(
            text(
                "SELECT b.id, u.email, u.name AS user_name, e.name AS event_name, e.venue, "
                "       e.category, e.starts_at, e.origin, e.destination, b.tickets, "
                "       b.seat_labels, b.total_price "
                "FROM bookings b "
                "JOIN users u ON u.id = b.user_id JOIN events e ON e.id = b.event_id "
                "WHERE b.id = :id"
            ),
            {"id": booking_id},
        ).one()
        return Ticket(
            booking_id=t.id,
            email=t.email,
            user_name=t.user_name,
            event_name=t.event_name,
            venue=t.venue,
            category=t.category,
            starts_at=t.starts_at,
            origin=t.origin,
            destination=t.destination,
            tickets=t.tickets,
            seat_labels=t.seat_labels,
            total=t.total_price,
        )

    def release(self, booking_id: uuid.UUID) -> None:
        self.session.execute(
            text("UPDATE bookings SET confirmation_claimed_at = NULL WHERE id = :id"),
            {"id": booking_id},
        )

    def mark_sent(self, booking_id: uuid.UUID, now: datetime) -> None:
        self.session.execute(
            text("UPDATE bookings SET confirmation_sent_at = :now WHERE id = :id"),
            {"id": booking_id, "now": now},
        )

    def due(self, now: datetime, limit: int) -> list[uuid.UUID]:
        """Confirmed, not yet emailed, not claimed (or the claim went stale), event still ahead."""
        return list(
            self.session.scalars(
                text(
                    "SELECT b.id FROM bookings b JOIN events e ON e.id = b.event_id "
                    "WHERE b.status = 'confirmed' AND b.confirmation_sent_at IS NULL "
                    "  AND (b.confirmation_claimed_at IS NULL "
                    "       OR b.confirmation_claimed_at < :stale)"
                    "  AND e.starts_at > :now "
                    "ORDER BY b.booked_at LIMIT :limit"
                ),
                {"now": now, "stale": now - LEASE, "limit": limit},
            )
        )


class MailerLike(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class ConfirmationMailer:
    def __init__(
        self,
        repo: ConfirmationStore,
        mailer: MailerLike,
        *,
        commit: Callable[[], None],
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.repo, self.mailer, self.commit, self.now = repo, mailer, commit, now

    def send(self, booking_id: uuid.UUID, *, now: datetime | None = None) -> bool:
        """Email this booking's ticket if it's confirmed and nobody else is. True if it went out."""
        now = now or self.now()
        ticket = self.repo.claim(booking_id, now)
        if ticket is None:
            return False
        self.commit()  # hold the lease before the slow network call
        try:
            self.mailer.send(ticket_email(ticket))
        except EmailSendFailed:
            log.warning("Ticket email to %s not sent; will retry", mask_email(ticket.email))
            self.repo.release(booking_id)
            self.commit()
            return False
        except Exception:
            # Anything unexpected: give the claim back and move on, so one bad ticket can't
            # stop the others (the sweep retries it later).
            log.exception("Ticket email for booking %s failed unexpectedly", booking_id)
            self.repo.release(booking_id)
            self.commit()
            return False
        self.repo.mark_sent(booking_id, self.now())
        self.commit()
        return True


def send_due_confirmations(
    mailer: ConfirmationMailer, repo: ConfirmationStore, *, now: datetime
) -> int:
    """The sweep's email step: retry tickets that never went out."""
    return sum(mailer.send(booking_id, now=now) for booking_id in repo.due(now, SWEEP_BATCH))


def ticket_email(t: Ticket) -> EmailMessage:
    word = WORDS.get(t.category, "booking")
    when = t.starts_at.astimezone(IST).strftime("%a %d %b %Y, %I:%M %p").replace(" 0", " ")
    seats_word = "Berths" if t.category == "train" else "Seats"
    route = f"{t.origin} to {t.destination}\n" if t.origin and t.destination else ""
    lines = [
        f"Hi {t.user_name},",
        "",
        f"Your {word} is booked. Here's your ticket.",
        "",
        t.event_name,
        f"{route}{t.venue}",
        f"{when} (IST)",
    ]
    if t.seat_labels:
        lines.append(f"{seats_word}: {', '.join(t.seat_labels)}")
    lines += [
        f"Tickets: {t.tickets}",
        f"Total: {_rupees(t.total)}",
        f"Booking ref: {str(t.booking_id)[:8].upper()}",
        "",
        f"See it any time in My bookings: {_app_url()}/bookings",
        "",
        "Sanchara",
    ]
    subject = _one_line(f"Your {word} is booked: {t.event_name}")
    return EmailMessage(to=t.email, subject=subject, text="\n".join(lines))


def _one_line(text: str) -> str:
    """Never let listing text add lines to an email header."""
    return " ".join(text.split())


def _rupees(amount: Decimal) -> str:
    whole = amount == amount.to_integral_value()
    return f"₹{amount:,.0f}" if whole else f"₹{amount:,.2f}"


def _app_url() -> str:
    origins = get_settings().cors_origin_list
    return origins[0] if origins else "http://localhost:5173"


def send_in_new_session(booking_id: uuid.UUID) -> None:
    """Background task: runs after the response, with its own session and the configured sender."""
    from app.email.factory import build_mailer

    with sessionmaker(bind=get_engine())() as session:
        try:
            ConfirmationMailer(
                ConfirmationRepository(session), build_mailer(session), commit=session.commit
            ).send(booking_id)
        except Exception:  # a background email must never take anything else down
            log.exception("Ticket email task failed")


def get_confirmation_sender() -> Callable[[uuid.UUID], object]:
    """What a router schedules after a booking is confirmed (overridden in tests)."""
    return send_in_new_session
