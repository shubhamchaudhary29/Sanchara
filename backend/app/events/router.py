import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.auth.dependencies import AdminUser, CurrentUser
from app.core.db import DbSession
from app.events.repository import EventRepository
from app.events.schemas import EventCreate, EventOut, EventPage, EventUpdate
from app.events.service import EventService

router = APIRouter(prefix="/api/events", tags=["events"])


def _service(db: DbSession) -> EventService:
    return EventService(EventRepository(db))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=EventOut)
def create_event(body: EventCreate, db: DbSession, _: AdminUser) -> EventOut:
    return EventOut.model_validate(_service(db).create(body))


Limit = Annotated[int, Query(ge=1, description="Page size; values above 100 are capped at 100.")]
Offset = Annotated[int, Query(ge=0)]


@router.get("", response_model=EventPage)
def list_events(db: DbSession, _: CurrentUser, limit: Limit = 20, offset: Offset = 0) -> EventPage:
    events, total, applied_limit = _service(db).list_upcoming(limit=limit, offset=offset)
    return EventPage(
        items=[EventOut.model_validate(e) for e in events],
        total=total,
        limit=applied_limit,
        offset=offset,
    )


@router.put("/{event_id}", response_model=EventOut)
def update_event(event_id: uuid.UUID, body: EventUpdate, db: DbSession, _: AdminUser) -> EventOut:
    return EventOut.model_validate(_service(db).update(event_id, body))
