import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, computed_field

from app.bookings.models import BookingStatus


class BookRequest(BaseModel):
    # StrictInt: "2", 2.5 and null are rejected instead of being coerced.
    tickets: StrictInt = Field(ge=1)


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    event_id: uuid.UUID
    tickets: int
    unit_price: Decimal
    total_price: Decimal
    status: str
    booked_at: datetime
    cancelled_at: datetime | None = None


class BookingEventSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    venue: str
    category: str
    starts_at: datetime


class MyBookingOut(BookingOut):
    event: BookingEventSummary

    @computed_field
    @property
    def can_cancel(self) -> bool:
        return self.status == BookingStatus.CONFIRMED and self.event.starts_at > datetime.now(UTC)


class MyBookingPage(BaseModel):
    items: list[MyBookingOut]
    total: int
    limit: int
    offset: int
