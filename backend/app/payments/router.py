import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel, Field

from app.auth.dependencies import CurrentUser
from app.bookings.confirmation import get_confirmation_sender
from app.bookings.repository import BookingRepository
from app.bookings.schemas import BookingOut
from app.core.db import DbSession
from app.core.errors import ServiceUnavailableError
from app.payments.dependencies import get_gateway
from app.payments.gateway import PaymentGateway
from app.payments.repository import PaymentRepository
from app.payments.service import PaymentService

router = APIRouter(prefix="/api", tags=["payments"])


class VerifyRequest(BaseModel):
    razorpay_payment_id: str = Field(min_length=1, max_length=64)
    razorpay_signature: str = Field(min_length=1, max_length=128)


@router.post("/bookings/{booking_id}/payment/verify", response_model=BookingOut)
def verify_payment(
    booking_id: uuid.UUID,
    body: VerifyRequest,
    db: DbSession,
    user: CurrentUser,
    gateway: Annotated[PaymentGateway | None, Depends(get_gateway)],
    background: BackgroundTasks,
    send_ticket: Annotated[Callable[[uuid.UUID], object], Depends(get_confirmation_sender)],
) -> BookingOut:
    if gateway is None:
        raise ServiceUnavailableError("Payments are switched off.", code="PAYMENT_UNAVAILABLE")
    service = PaymentService(
        BookingRepository(db), PaymentRepository(db), gateway, commit=db.commit
    )
    booking = service.verify(
        booking_id=booking_id,
        user_id=user.id,
        payment_id=body.razorpay_payment_id,
        signature=body.razorpay_signature,
    )
    if booking.status == "confirmed":
        db.commit()  # background tasks run before get_db commits; the task must see this booking
        background.add_task(send_ticket, booking.id)  # sent at most once
    return BookingOut.model_validate(booking)
