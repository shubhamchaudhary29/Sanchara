import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictInt, computed_field

Category = Literal["concert", "conference", "sports", "theatre"]
Money = Decimal


class EventCreate(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    venue: str = Field(min_length=1, max_length=200)
    category: Category
    starts_at: AwareDatetime
    ticket_price: Money = Field(ge=0, max_digits=10, decimal_places=2)
    seats_available: StrictInt = Field(ge=0)


class EventUpdate(BaseModel):
    """Partial update. No seats here: they change only via add-seats and bookings."""

    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    venue: str | None = Field(default=None, min_length=1, max_length=200)
    category: Category | None = None
    starts_at: AwareDatetime | None = None
    ticket_price: Money | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    venue: str
    category: str
    starts_at: datetime
    # Serialised as a string ("2500.00") so no precision is lost on the way to the client.
    ticket_price: Money
    seats_available: int

    @computed_field
    @property
    def can_book(self) -> bool:
        return self.seats_available > 0 and self.starts_at > datetime.now(UTC)


class EventPage(BaseModel):
    items: list[EventOut]
    total: int
    limit: int
    offset: int
