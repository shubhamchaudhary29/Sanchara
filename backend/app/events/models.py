import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.vendors.models import Vendor

CATEGORIES = ("movie", "train", "bus", "flight")
TRANSPORT = ("train", "bus", "flight")
ROUTE_RULE = (
    "(category = 'movie' AND origin IS NULL AND destination IS NULL AND arrives_at IS NULL)"
    " OR (category IN ('train', 'bus', 'flight') AND origin IS NOT NULL"
    " AND destination IS NOT NULL AND arrives_at > starts_at)"
)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("seats_available >= 0", name="ck_events_seats_non_negative"),
        CheckConstraint(
            "ticket_price = 0 OR ticket_price >= 1", name="ck_events_price_zero_or_at_least_one"
        ),
        CheckConstraint(
            "category IN ('movie', 'train', 'bus', 'flight')", name="ck_events_category"
        ),
        CheckConstraint(ROUTE_RULE, name="ck_events_route"),
        UniqueConstraint("source", "external_id", name="uq_events_source_external_id"),
        CheckConstraint("seats_available <= seat_capacity", name="ck_events_seats_within_capacity"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    venue: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(20))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ticket_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    seats_available: Mapped[int] = mapped_column(Integer)
    # How many seats the layout has. Starts equal to seats_available; add-seats raises both.
    seat_capacity: Mapped[int] = mapped_column(
        Integer, default=lambda ctx: ctx.get_current_parameters()["seats_available"]
    )
    # Train, bus and flight only. For those, `venue` is the departure station, stand or airport.
    origin: Mapped[str | None] = mapped_column(String(120), default=None)
    destination: Mapped[str | None] = mapped_column(String(120), default=None)
    arrives_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    operator: Mapped[str | None] = mapped_column(String(120), default=None)
    # Where the listing came from: "manual" (admin) or an import source, keyed by external_id.
    source: Mapped[str] = mapped_column(String(20), default="manual", server_default="manual")
    external_id: Mapped[str | None] = mapped_column(String(120), default=None)
    # The vendor that owns this listing; NULL for platform listings (admin or import).
    vendor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vendors.id", ondelete="RESTRICT"), index=True, default=None
    )
    # Loaded in the same query as the listing (no N+1), for "by <business>" on cards.
    vendor: Mapped[Vendor | None] = relationship(lazy="joined")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
