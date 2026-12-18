import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, computed_field, model_validator

from app.bookings.models import BookingStatus


class BookRequest(BaseModel):
    """Either the seats picked on the map, or just how many (the server picks them)."""

    tickets: StrictInt | None = Field(default=None, ge=1, le=10)
    seats: list[str] | None = Field(default=None, min_length=1, max_length=10)

    @model_validator(mode="after")
    def _one_way(self) -> "BookRequest":
        if (self.tickets is None) == (self.seats is None):
            raise ValueError("Send either the seats you picked or how many tickets you want.")
        if self.seats is not None and len(set(self.seats)) != len(self.seats):
            raise ValueError("Each seat can be picked once.")
        return self

    @property
    def count(self) -> int:
        return len(self.seats) if self.seats is not None else self.tickets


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
        return self.status == BookingStatus.CONFIRMED and self.event.starts_at > datetime.now(UTC)


class MyBookingPage(BaseModel):
    items: list[MyBookingOut]
    total: int
    limit: int
    offset: int


class SeatOut(BaseModel):
    label: str
    row: int
    col: int
    taken: bool


class SeatMapOut(BaseModel):
    scheme: str
    rows: int
    columns: int
    aisles_after: list[int]
    picks: str  # "customer" picks on the map, or the "server" assigns
    seats: list[SeatOut]
