"""Business rules for events. No FastAPI or SQL in here."""

import uuid
from collections.abc import Callable
from datetime import datetime
from types import SimpleNamespace

from app.core.errors import ConflictError, DomainValidationError, NotFoundError
from app.core.paging import cap_page_size, utc_now
from app.events.models import TRANSPORT, Event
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

    @staticmethod
    def _require_valid_route(event: Event | SimpleNamespace) -> None:
        """Train, bus and flight need a route that arrives after it departs; movies have none."""
        route = (event.origin, event.destination, event.arrives_at)
        problems = []
        if event.category in TRANSPORT:
            for field, value in zip(("origin", "destination", "arrives_at"), route, strict=True):
                if value is None:
                    message = f"Required for a {event.category}."
                    problems.append({"field": field, "message": message})
            if event.arrives_at is not None and event.arrives_at <= event.starts_at:
                problems.append({"field": "arrives_at", "message": "Must be after starts_at."})
        else:
            for field, value in zip(("origin", "destination", "arrives_at"), route, strict=True):
                if value is not None:
                    problems.append({"field": field, "message": "A movie has no route."})
        if problems:
            raise DomainValidationError("The route doesn't match the category.", details=problems)

    def create(self, data: EventCreate, *, vendor_id: uuid.UUID | None = None) -> Event:
        self._require_future(data.starts_at)
        event = Event(**data.model_dump(), vendor_id=vendor_id)
        self._require_valid_route(event)
        event.code = event.code.strip()
        return self.events.add(event)

    def list_upcoming(self, *, limit: int, offset: int) -> tuple[list[Event], int, int]:
        """Upcoming, non-deleted events, soonest first. Returns (events, total, applied limit)."""
        limit = cap_page_size(limit)
        events, total = self.events.list_upcoming(now=self.now(), limit=limit, offset=offset)
        return events, total, limit

    def movies(self, *, q: str | None, limit: int, offset: int) -> tuple[list[dict], int, int]:
        limit = cap_page_size(limit)
        items, total = self.events.movies(now=self.now(), q=q, limit=limit, offset=offset)
        return items, total, limit

    def get(self, event_id: uuid.UUID, *, vendor_id: uuid.UUID | None = None) -> Event:
        event = self.events.get_active(event_id, vendor_id=vendor_id)
        if event is None:
            raise NotFoundError("Event not found.")
        return event

    def update(
        self, event_id: uuid.UUID, data: EventUpdate, *, vendor_id: uuid.UUID | None = None
    ) -> Event:
        event = self.get(event_id, vendor_id=vendor_id)
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        # Route fields may be cleared with an explicit null (a trip turned into a movie).
        for field in ("origin", "destination", "arrives_at", "operator"):
            if field in data.model_fields_set and getattr(data, field) is None:
                changes[field] = None
        if "starts_at" in changes:
            self._require_future(changes["starts_at"])
        if "code" in changes:
            changes["code"] = changes["code"].strip()
        # Check the combined result before touching the tracked row.
        fields = ("category", "starts_at", "origin", "destination", "arrives_at")
        merged = SimpleNamespace(**{f: changes.get(f, getattr(event, f)) for f in fields})
        self._require_valid_route(merged)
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

    def add_seats(
        self, event_id: uuid.UUID, seats: int, *, vendor_id: uuid.UUID | None = None
    ) -> Event:
        if not self.events.add_seats(event_id, seats, vendor_id=vendor_id):
            raise NotFoundError("Event not found.")
        return self.get(event_id, vendor_id=vendor_id)

    def delete(self, event_id: uuid.UUID, *, vendor_id: uuid.UUID | None = None) -> None:
        """Soft delete, so booking history keeps pointing at a real event."""
        self.get(event_id, vendor_id=vendor_id)
        if not self.events.soft_delete_if_unbooked(event_id, now=self.now(), vendor_id=vendor_id):
            raise ConflictError(
                "This event still has confirmed or unpaid bookings. "
                "Cancel them, or let unpaid ones expire, before deleting it.",
                code="EVENT_HAS_BOOKINGS",
            )
