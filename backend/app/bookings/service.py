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
        event = self.events.get_active(event_id)
        if event is None:
            raise NotFoundError("Event not found.")
        if event.starts_at <= self.now():
            raise ConflictError("This event has already started.", code="EVENT_STARTED")
        if tickets > event.seats_available:
            raise ConflictError(
                f"Only {event.seats_available} seats are left for this event.",
                code="NOT_ENOUGH_SEATS",
                details={"requested": tickets, "available": event.seats_available},
            )
        # Read, check, then write. Simple, but not safe under concurrent bookings (see TB-14).
        event.seats_available -= tickets
        return self.bookings.add(
            Booking(
                user_id=user_id,
                event_id=event.id,
                tickets=tickets,
                unit_price=event.ticket_price,
                total_price=event.ticket_price * tickets,
                status="confirmed",
            )
        )
