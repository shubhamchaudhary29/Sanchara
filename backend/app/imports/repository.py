"""All SQL for imports."""

import uuid
from typing import Protocol

from sqlalchemy import exists, select

from app.bookings.models import Booking
from app.events.models import Event


class ImportStore(Protocol):
    def find(self, source: str, external_ids: list[str]) -> dict[str, Event]: ...
    def has_bookings(self, event_id: uuid.UUID) -> bool: ...
    def add(self, event: Event) -> None: ...
    def flush(self) -> None: ...


class ImportRepository:
    def __init__(self, session) -> None:
        self.session = session

    def find(self, source: str, external_ids: list[str]) -> dict[str, Event]:
        rows = self.session.scalars(
            select(Event).where(Event.source == source, Event.external_id.in_(external_ids))
        )
        return {e.external_id: e for e in rows}

    def has_bookings(self, event_id: uuid.UUID) -> bool:
        return bool(self.session.scalar(select(exists().where(Booking.event_id == event_id))))

    def add(self, event: Event) -> None:
        self.session.add(event)

    def flush(self) -> None:
        self.session.flush()
