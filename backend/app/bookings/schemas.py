import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt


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
