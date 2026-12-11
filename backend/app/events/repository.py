"""All SQL for events."""

import uuid
from datetime import datetime
from typing import Protocol

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.events.models import Event


class EventStore(Protocol):
    def add(self, event: Event) -> Event: ...
    def get_active(self, event_id: uuid.UUID) -> Event | None: ...
    def save(self, event: Event) -> Event: ...
    def list_upcoming(
        self, *, now: datetime, limit: int, offset: int
    ) -> tuple[list[Event], int]: ...


def _code_taken() -> ConflictError:
    return ConflictError("An event with this code already exists.", code="EVENT_CODE_TAKEN")


class EventRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, event: Event) -> Event:
        try:
            # The unique constraint decides, so two admins can't create the same code at once.
            with self.session.begin_nested():
                self.session.add(event)
                self.session.flush()
        except IntegrityError as exc:
            raise _code_taken() from exc
        return event

    def _page(self, query: Select, *, limit: int, offset: int) -> tuple[list[Event], int]:
        total = self.session.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = self.session.scalars(
            query.order_by(Event.starts_at, Event.id).limit(limit).offset(offset)
        ).all()
        return list(rows), total

    @staticmethod
    def _upcoming(now: datetime) -> Select:
        return select(Event).where(Event.deleted_at.is_(None), Event.starts_at > now)

    def list_upcoming(self, *, now: datetime, limit: int, offset: int) -> tuple[list[Event], int]:
        return self._page(self._upcoming(now), limit=limit, offset=offset)

    def get_active(self, event_id: uuid.UUID) -> Event | None:
        """An event that hasn't been soft-deleted."""
        return self.session.scalar(
            select(Event).where(Event.id == event_id, Event.deleted_at.is_(None))
        )

    def save(self, event: Event) -> Event:
        try:
            with self.session.begin_nested():
                self.session.flush()
        except IntegrityError as exc:
            raise _code_taken() from exc
        self.session.refresh(event)
        return event
