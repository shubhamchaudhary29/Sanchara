import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

STATUSES = ("pending", "verified", "rejected", "suspended")


class Vendor(Base):
    """A business selling on Sanchara. Its status is read on every request, never put in tokens."""

    __tablename__ = "vendors"
    __table_args__ = (
        CheckConstraint(
            "categories <@ ARRAY['movie', 'train', 'bus', 'flight']::varchar[] "
            "AND cardinality(categories) >= 1",
            name="ck_vendors_categories",
        ),
        CheckConstraint(
            "status IN ('pending', 'verified', 'rejected', 'suspended')", name="ck_vendors_status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), unique=True
    )
    business_name: Mapped[str] = mapped_column(String(120))
    contact_phone: Mapped[str] = mapped_column(String(20))
    categories: Mapped[list[str]] = mapped_column(ARRAY(String(10)))
    status: Mapped[str] = mapped_column(String(10), default="pending", server_default="pending")
    status_reason: Mapped[str | None] = mapped_column(String(500), default=None)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), default=None
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
