from fastapi import APIRouter, status

from app.auth.dependencies import AdminUser
from app.core.db import DbSession
from app.events.repository import EventRepository
from app.events.schemas import EventCreate, EventOut
from app.events.service import EventService

router = APIRouter(prefix="/api/events", tags=["events"])


def _service(db: DbSession) -> EventService:
    return EventService(EventRepository(db))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=EventOut)
def create_event(body: EventCreate, db: DbSession, _: AdminUser) -> EventOut:
    return EventOut.model_validate(_service(db).create(body))
