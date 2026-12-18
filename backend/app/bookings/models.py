import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.events.models import Event


class BookingStatus(StrEnum):
    """The states a booking can be in. Stored as plain text; the CHECK constraint matches."""

    PENDING_PAYMENT = "pending_payment"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("tickets BETWEEN 1 AND 10", name="ck_bookings_tickets_one_to_ten"),
        CheckConstraint(
            "status IN ('pending_payment', 'confirmed', 'cancelled', 'expired')",
            name="ck_bookings_status",
        ),
        Index(
            "uq_bookings_one_pending_per_user_event",
            "user_id",
            "event_id",
            unique=True,
            postgresql_where=text("status = 'pending_payment'"),
        ),
        UniqueConstraint("user_id", "idempotency_key", name="uq_bookings_user_idempotency_key"),
        Index("ix_bookings_user_booked_at", "user_id", "booked_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="RESTRICT"))
    tickets: Mapped[int] = mapped_column(Integer)
    # The ticket price at the moment of booking, so later price changes never alter this booking.
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    total_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(20), default=BookingStatus.CONFIRMED)
    booked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), default=None)
    # The seats this booking got, kept for the ticket even after they are released.
    seat_labels: Mapped[list[str] | None] = mapped_column(ARRAY(String(8)), default=None)
    # Payments (v2). amount_paise is fixed at booking time; every gateway call uses it.
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    provider_order_id: Mapped[str | None] = mapped_column(String(64), unique=True, default=None)
    amount_paise: Mapped[int | None] = mapped_column(BigInteger, default=None)
    # The ticket email: claimed by one sender at a time, stamped once it went out.
    confirmation_claimed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    confirmation_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    currency: Mapped[str] = mapped_column(String(3), default="INR", server_default="INR")

    event: Mapped[Event] = relationship(lazy="raise")


class BookingSeat(Base):
    """One held or sold seat. The row exists only while its booking is live."""

    __tablename__ = "booking_seats"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT"), primary_key=True
    )
    seat_label: Mapped[str] = mapped_column(String(8), primary_key=True)
    booking_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), index=True
    )
