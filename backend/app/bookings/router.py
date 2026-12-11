import uuid

from fastapi import APIRouter, status

from app.auth.dependencies import CurrentUser
from app.bookings.repository import BookingRepository
from app.bookings.schemas import BookingOut, BookRequest
from app.bookings.service import BookingService
from app.core.db import DbSession
from app.events.repository import EventRepository

router = APIRouter(prefix="/api", tags=["bookings"])


def _service(db: DbSession) -> BookingService:
    return BookingService(EventRepository(db), BookingRepository(db))


@router.post(
    "/events/{event_id}/book", status_code=status.HTTP_201_CREATED, response_model=BookingOut
)
def book_tickets(
    event_id: uuid.UUID, body: BookRequest, db: DbSession, user: CurrentUser
) -> BookingOut:
    booking = _service(db).book(user_id=user.id, event_id=event_id, tickets=body.tickets)
    return BookingOut.model_validate(booking)
