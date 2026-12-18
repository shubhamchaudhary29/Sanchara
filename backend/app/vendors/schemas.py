import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Category = Literal["movie", "train", "bus", "flight"]


class VendorApplication(BaseModel):
    business_name: str = Field(min_length=2, max_length=120)
    contact_phone: str = Field(pattern=r"^\+?[0-9][0-9 \-]{6,18}[0-9]$")
    categories: list[Category] = Field(min_length=1, max_length=4)

    @field_validator("categories")
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        return sorted(set(value))


class ReviewRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class VendorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_name: str
    contact_phone: str
    categories: list[str]
    status: str
    status_reason: str | None
    reviewed_at: datetime | None
    created_at: datetime


class AdminVendorOut(VendorOut):
    """What an admin sees: the applicant's account too, so they can get in touch."""

    user_name: str
    user_email: str


class AdminVendorPage(BaseModel):
    items: list[AdminVendorOut]
    total: int


class SalesRow(BaseModel):
    listing_id: uuid.UUID
    code: str
    name: str
    category: str
    starts_at: datetime
    deleted: bool
    bookings: int
    tickets: int
    revenue: Decimal


class SalesTotals(BaseModel):
    bookings: int
    tickets: int
    revenue: Decimal


class SalesReport(BaseModel):
    items: list[SalesRow]
    totals: SalesTotals
