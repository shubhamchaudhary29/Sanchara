import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, computed_field


class BookRequest(BaseModel):
    # StrictInt: "2", 2.5 and null are rejected instead of being coerced.
    tickets: StrictInt = Field(ge=1, le=10)


class PaymentOut(BaseModel):
    """Opens Razorpay Checkout for a pending booking."""

    model_config = ConfigDict(from_attributes=True)

    order_id: str
    key_id: str
    amount_paise: int
    currency: str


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
    expires_at: datetime | None = None
    amount_paise: int | None = None
    currency: str = "INR"
    payment: PaymentOut | None = None
    seat_labels: list[str] | None = None


class BookingEventSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    venue: str
    category: str
    starts_at: datetime


class RefundOut(BaseModel):
    status: str  # "pending" until Razorpay has it, then "processed"
    amount_paise: int


class MyBookingOut(BookingOut):
    event: BookingEventSummary
    refund: RefundOut | None = None

    @computed_field
    @property
    def can_cancel(self) -> bool:
        return self.status == "confirmed" and self.event.starts_at > datetime.now(UTC)


class MyBookingPage(BaseModel):
    items: list[MyBookingOut]
    total: int
    limit: int
    offset: int
