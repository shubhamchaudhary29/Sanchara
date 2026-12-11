"""Business rules for events. No FastAPI or SQL in here."""

from collections.abc import Callable
from datetime import UTC, datetime

from app.core.errors import DomainValidationError
from app.events.models import Event
from app.events.repository import EventStore
from app.events.schemas import EventCreate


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
