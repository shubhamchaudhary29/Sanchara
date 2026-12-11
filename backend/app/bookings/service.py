"""Business rules for bookings. No FastAPI or SQL in here."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from app.bookings.models import Booking
from app.bookings.repository import BookingStore
from app.core.errors import ConflictError, NotFoundError
from app.events.repository import EventStore


def _utc_now() -> datetime:
    return datetime.now(UTC)


class BookingService:
    def __init__(
        self,
        events: EventStore,
        bookings: BookingStore,
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self.events = events
        self.bookings = bookings
        self.now = now

    def book(self, *, user_id: uuid.UUID, event_id: uuid.UUID, tickets: int) -> Booking:
        now = self.now()
        price = self.events.reserve_seats(event_id, tickets, now=now)
        if price is None:
            raise self._why_refused(event_id, tickets, now)
        return self.bookings.add(
            Booking(
                user_id=user_id,
                event_id=event_id,
                tickets=tickets,
                unit_price=price,
                total_price=price * tickets,
                status="confirmed",
            )
        )

    def _why_refused(self, event_id: uuid.UUID, tickets: int, now: datetime) -> Exception:
        """The atomic reservation took nothing; work out which rule stopped it."""
        event = self.events.get_active(event_id)
        if event is None:
            return NotFoundError("Event not found.")
        if event.starts_at <= now:
            return ConflictError("This event has already started.", code="EVENT_STARTED")
        return ConflictError(
            f"Only {event.seats_available} seats are left for this event.",
            code="NOT_ENOUGH_SEATS",
            details={"requested": tickets, "available": event.seats_available},
        )
