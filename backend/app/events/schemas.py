import re
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    computed_field,
    field_validator,
)

Category = Literal["movie", "train", "bus", "flight"]
Money = Decimal


def _zero_or_at_least_one(price: Decimal | None) -> Decimal | None:
    if price is not None and 0 < price < 1:
        raise ValueError("Must be 0 (free) or at least 1.00.")
    return price


Place = Field(default=None, min_length=1, max_length=120)

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_TEXT_FIELDS = ("name", "venue", "origin", "destination", "operator")


def _no_control_characters(value: str | None) -> str | None:
    """Listing text ends up in email subjects and on tickets: one line, no control characters."""
    if value is not None and _CONTROL.search(value):
        raise ValueError("Use a single line of text, without line breaks or tabs.")
    return value


class EventCreate(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    venue: str = Field(min_length=1, max_length=200)
    category: Category
    starts_at: AwareDatetime
    ticket_price: Money = Field(ge=0, max_digits=10, decimal_places=2)
    seats_available: StrictInt = Field(ge=0)
    origin: str | None = Place
    destination: str | None = Place
    arrives_at: AwareDatetime | None = None
    operator: str | None = Place

    _price = field_validator("ticket_price")(_zero_or_at_least_one)
    _text = field_validator(*_TEXT_FIELDS)(_no_control_characters)


class EventUpdate(BaseModel):
    """Partial update. No seats here: they change only via add-seats and bookings."""

    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    venue: str | None = Field(default=None, min_length=1, max_length=200)
    category: Category | None = None
    starts_at: AwareDatetime | None = None
    ticket_price: Money | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    origin: str | None = Place
    destination: str | None = Place
    arrives_at: AwareDatetime | None = None
    operator: str | None = Place

    _text = field_validator(*_TEXT_FIELDS)(_no_control_characters)

    _price = field_validator("ticket_price")(_zero_or_at_least_one)


class AddSeatsRequest(BaseModel):
    seats: StrictInt = Field(ge=1)


class SellerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    business_name: str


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
    origin: str | None
    destination: str | None
    arrives_at: datetime | None
    operator: str | None
    source: str
    vendor: SellerOut | None = None

    @computed_field
    @property
    def can_book(self) -> bool:
        return self.seats_available > 0 and self.starts_at > datetime.now(UTC)


class EventPage(BaseModel):
    items: list[EventOut]
    total: int
    limit: int
    offset: int


@dataclass(frozen=True)
class EventFilters:
    """Search filters. Every field is optional; the ones that are set are combined with AND."""

    q: str | None = None
    venue: str | None = None
    category: str | None = None
    origin: str | None = None
    destination: str | None = None
    movie: str | None = None  # exact title, any case (a movie's own page)
    on_date: date | None = None
    date_from: date | None = None
    date_to: date | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None


class MovieOut(BaseModel):
    title: str
    next_show: datetime
    from_price: Money
    shows: int
    cinemas: int


class MoviePage(BaseModel):
    items: list[MovieOut]
    total: int
    limit: int
    offset: int
