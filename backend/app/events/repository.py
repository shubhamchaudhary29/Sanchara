"""All SQL for events."""

from typing import Protocol

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.events.models import Event


class EventStore(Protocol):
    def add(self, event: Event) -> Event: ...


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
