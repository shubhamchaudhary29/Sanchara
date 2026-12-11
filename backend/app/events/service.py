"""Business rules for events. No FastAPI or SQL in here."""

from collections.abc import Callable
from datetime import UTC, datetime

from app.core.errors import DomainValidationError
from app.events.models import Event
from app.events.repository import EventStore
from app.events.schemas import EventCreate

MAX_PAGE_SIZE = 100


def _utc_now() -> datetime:
    return datetime.now(UTC)


class EventService:
    def __init__(self, events: EventStore, now: Callable[[], datetime] = _utc_now) -> None:
        self.events = events
        self.now = now

    def _require_future(self, starts_at: datetime) -> None:
        if starts_at <= self.now():
            raise DomainValidationError(
                "The event must start in the future.",
                details=[{"field": "starts_at", "message": "Must be in the future."}],
            )

    def create(self, data: EventCreate) -> Event:
        self._require_future(data.starts_at)
        event = Event(**data.model_dump())
        event.code = event.code.strip()
        return self.events.add(event)

    def list_upcoming(self, *, limit: int, offset: int) -> tuple[list[Event], int, int]:
        """Upcoming, non-deleted events, soonest first. Returns (events, total, applied limit)."""
        limit = min(limit, MAX_PAGE_SIZE)
        events, total = self.events.list_upcoming(now=self.now(), limit=limit, offset=offset)
        return events, total, limit
