import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Response, status

from app.auth.dependencies import CurrentUser
from app.bookings.confirmation import get_confirmation_sender
from app.bookings.repository import BookingRepository, When
from app.bookings.schemas import (
    BookingOut,
    BookRequest,
    MyBookingOut,
    MyBookingPage,
    PaymentOut,
    RefundOut,
    SeatMapOut,
)
from app.bookings.service import BookingService
from app.core.db import DbSession
from app.events.repository import EventRepository
from app.payments.checkout import CheckoutService
from app.payments.dependencies import get_gateway
from app.payments.gateway import PaymentGateway
from app.payments.refunds import RefundService
from app.payments.repository import PaymentRepository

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
    gateway: Annotated[PaymentGateway | None, Depends(get_gateway)],
    background: BackgroundTasks,
    send_ticket: Annotated[Callable[[uuid.UUID], object], Depends(get_confirmation_sender)],
    idempotency_key: Annotated[str | None, Header(max_length=100)] = None,
) -> BookingOut:
    request = {
        "user_id": user.id,
        "event_id": event_id,
        "tickets": body.count,
        "seats": body.seats,
        "idempotency_key": idempotency_key,
    }
    payment = None
    if gateway is None:
        booking, created = _service(db).book(**request)
    else:
        checkout = CheckoutService(_service(db), BookingRepository(db), gateway, commit=db.commit)
        booking, created, payment = checkout.book(**request)
    if not created:
        response.status_code = status.HTTP_200_OK
    if booking.status == "confirmed":
        # Commit now: background tasks run before get_db's own commit, and the task's separate
        # session must see this booking. The claim makes a replay send nothing more.
        db.commit()
        background.add_task(send_ticket, booking.id)
    out = BookingOut.model_validate(booking)
    out.payment = payment and PaymentOut.model_validate(payment)
    return out


@router.get("/bookings/me", response_model=MyBookingPage)
def my_bookings(
    db: DbSession,
    user: CurrentUser,
    gateway: Annotated[PaymentGateway | None, Depends(get_gateway)],
    limit: Annotated[int, Query(ge=1)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    when: Annotated[When | None, Query()] = None,
) -> MyBookingPage:
    bookings, total, applied_limit = _service(db).list_mine(
        user.id, limit=limit, offset=offset, when=when
    )
    refunds = PaymentRepository(db).refunds_by_booking([b.id for b in bookings])
    items = []
    for booking in bookings:
        item = MyBookingOut.model_validate(booking)
        if (
            gateway is not None
            and booking.status == "pending_payment"
            and booking.provider_order_id
        ):
            item.payment = PaymentOut(
                order_id=booking.provider_order_id,
                key_id=gateway.key_id,
                amount_paise=booking.amount_paise,
                currency=booking.currency,
            )
        if booking.id in refunds:
            status, amount = refunds[booking.id]
            item.refund = RefundOut(status=status, amount_paise=amount)
        items.append(item)
    return MyBookingPage(
        items=items,
        total=total,
        limit=applied_limit,
        offset=offset,
    )


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(
    booking_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    gateway: Annotated[PaymentGateway | None, Depends(get_gateway)],
) -> BookingOut:
    if gateway is None:
        booking = _service(db).cancel(booking_id=booking_id, user_id=user.id)
    else:
        refunds = RefundService(_service(db), PaymentRepository(db), gateway, commit=db.commit)
        booking = refunds.cancel(booking_id=booking_id, user_id=user.id)
    return BookingOut.model_validate(booking)


@router.get("/events/{event_id}/seats", response_model=SeatMapOut)
def seat_map(event_id: uuid.UUID, db: DbSession, _: CurrentUser) -> SeatMapOut:
    return SeatMapOut.model_validate(_service(db).seat_map(event_id))
