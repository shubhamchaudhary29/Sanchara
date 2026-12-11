import uuid
from typing import Annotated

from fastapi import APIRouter, Header, Query, Response, status

from app.auth.dependencies import CurrentUser
from app.bookings.repository import BookingRepository
from app.bookings.schemas import BookingOut, BookRequest, MyBookingOut, MyBookingPage
from app.bookings.service import BookingService
from app.core.db import DbSession
from app.events.repository import EventRepository

router = APIRouter(prefix="/api", tags=["bookings"])


def _service(db: DbSession) -> BookingService:
    return BookingService(EventRepository(db), BookingRepository(db))


@router.post(
    "/events/{event_id}/book",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingOut,
    responses={200: {"description": "Repeat of an earlier request with the same Idempotency-Key"}},
)
def book_tickets(
    event_id: uuid.UUID,
    body: BookRequest,
    db: DbSession,
    user: CurrentUser,
    response: Response,
    idempotency_key: Annotated[str | None, Header(max_length=100)] = None,
) -> BookingOut:
    booking, created = _service(db).book(
        user_id=user.id, event_id=event_id, tickets=body.tickets, idempotency_key=idempotency_key
    )
    if not created:
        response.status_code = status.HTTP_200_OK
    return BookingOut.model_validate(booking)


@router.get("/bookings/me", response_model=MyBookingPage)
def my_bookings(
    db: DbSession,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MyBookingPage:
    bookings, total, applied_limit = _service(db).list_mine(user.id, limit=limit, offset=offset)
    return MyBookingPage(
        items=[MyBookingOut.model_validate(b) for b in bookings],
        total=total,
        limit=applied_limit,
        offset=offset,
    )


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: uuid.UUID, db: DbSession, user: CurrentUser) -> BookingOut:
    return BookingOut.model_validate(_service(db).cancel(booking_id=booking_id, user_id=user.id))
