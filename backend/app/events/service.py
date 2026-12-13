"""Business rules for events. No FastAPI or SQL in here."""

import uuid
from collections.abc import Callable
from datetime import datetime

from app.core.errors import ConflictError, DomainValidationError, NotFoundError
from app.core.paging import cap_page_size, utc_now
from app.events.models import Event
from app.events.repository import EventStore
from app.events.schemas import EventCreate, EventFilters, EventUpdate


class EventService:
    def __init__(self, events: EventStore, now: Callable[[], datetime] = utc_now) -> None:
        self.events = events
        self.now = now

    def _require_future(self, starts_at: datetime) -> None:
        if starts_at <= self.now():
            raise DomainValidationError(
                "The event must start in the future.",
                details=[{"field": "starts_at", "message": "Must be in the future."}],
            )

    @staticmethod
    def _require_sensible_ranges(filters: EventFilters) -> None:
        """Reject a date or price range whose start is after its end, listing every problem."""
        problems = []
        if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
            problems.append({"field": "from", "message": "Must be on or before 'to'."})
        if (
            filters.min_price is not None
            and filters.max_price is not None
            and filters.min_price > filters.max_price
        ):
            problems.append({"field": "min_price", "message": "Must not exceed max_price."})
        if problems:
            raise DomainValidationError("The search filters are invalid.", details=problems)

    def create(self, data: EventCreate) -> Event:
        self._require_future(data.starts_at)
        event = Event(**data.model_dump())
        event.code = event.code.strip()
        return self.events.add(event)

    def list_upcoming(self, *, limit: int, offset: int) -> tuple[list[Event], int, int]:
        """Upcoming, non-deleted events, soonest first. Returns (events, total, applied limit)."""
        limit = cap_page_size(limit)
        events, total = self.events.list_upcoming(now=self.now(), limit=limit, offset=offset)
        return events, total, limit

    def get(self, event_id: uuid.UUID) -> Event:
        event = self.events.get_active(event_id)
        if event is None:
            raise NotFoundError("Event not found.")
        return event

    def update(self, event_id: uuid.UUID, data: EventUpdate) -> Event:
        event = self.get(event_id)
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        if "starts_at" in changes:
            self._require_future(changes["starts_at"])
        if "code" in changes:
            changes["code"] = changes["code"].strip()
        for field, value in changes.items():
            setattr(event, field, value)
        return self.events.save(event)

    def search(
        self, filters: EventFilters, *, limit: int, offset: int
    ) -> tuple[list[Event], int, int]:
        self._require_sensible_ranges(filters)
        limit = cap_page_size(limit)
        events, total = self.events.search(
            now=self.now(), filters=filters, limit=limit, offset=offset
        )
        return events, total, limit

    def add_seats(self, event_id: uuid.UUID, seats: int) -> Event:
        if not self.events.add_seats(event_id, seats):
            raise NotFoundError("Event not found.")
        return self.get(event_id)

    def delete(self, event_id: uuid.UUID) -> None:
        """Soft delete, so booking history keeps pointing at a real event."""
        self.get(event_id)
        if not self.events.soft_delete_if_unbooked(event_id, now=self.now()):
            raise ConflictError(
                "This event still has confirmed bookings. Cancel them before deleting it.",
                code="EVENT_HAS_BOOKINGS",
            )
