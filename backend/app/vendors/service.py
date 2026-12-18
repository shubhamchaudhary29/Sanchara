"""Business rules for vendors. No FastAPI or SQL in here."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

from app.auth.models import User
from app.core.errors import ConflictError, DomainValidationError, ForbiddenError, NotFoundError
from app.vendors.models import Vendor
from app.vendors.repository import VendorAlreadyExists, VendorStore
from app.vendors.schemas import VendorApplication


def _exists() -> ConflictError:
    return ConflictError(
        "You've already applied. Check your vendor status instead.", code="VENDOR_EXISTS"
    )


# action -> (from status, to status, reason required)
MOVES = {
    "verify": ("pending", "verified", False),
    "reject": ("pending", "rejected", True),
    "suspend": ("verified", "suspended", True),
    "reinstate": ("suspended", "verified", False),
}


def _utc_now() -> datetime:
    return datetime.now(UTC)


class VendorService:
    def __init__(self, vendors: VendorStore, now: Callable[[], datetime] = _utc_now) -> None:
        self.vendors = vendors
        self.now = now

    def apply(self, user: User, application: VendorApplication) -> Vendor:
        if user.role == "admin":
            raise ForbiddenError("Admins already manage every listing; they can't also be vendors.")
        details = application.model_dump()
        existing = self.vendors.for_user(user.id)
        if existing is not None:
            reapplied = self.vendors.reapply(existing.id, **details)
            if reapplied is None:
                raise _exists()
            return reapplied
        try:
            return self.vendors.add(Vendor(user_id=user.id, **details))
        except VendorAlreadyExists as exc:
            raise _exists() from exc

    def mine(self, user: User) -> Vendor:
        vendor = self.vendors.for_user(user.id)
        if vendor is None:
            raise NotFoundError("You haven't applied to sell on Sanchara.")
        return vendor

    def review(
        self, vendor_id: uuid.UUID, action: str, *, reason: str | None, admin: User
    ) -> Vendor:
        from_status, to_status, needs_reason = MOVES[action]
        reason = (reason or "").strip() or None
        if needs_reason and reason is None:
            raise DomainValidationError(
                f"Say why you {action} this vendor; they'll see it.",
                details=[{"field": "reason", "message": "Required."}],
            )
        moved = self.vendors.move(
            vendor_id,
            from_status=from_status,
            to_status=to_status,
            reason=reason if needs_reason else None,
            reviewer=admin.id,
            now=self.now(),
        )
        if moved is not None:
            return moved
        current = self.vendors.get(vendor_id)
        if current is None:
            raise NotFoundError("Vendor not found.")
        raise ConflictError(
            f"A {current.status} vendor can't be moved with '{action}'.",
            code="INVALID_VENDOR_TRANSITION",
            details={"status": current.status},
        )

    def list_for_admin(self, status: str | None):
        return self.vendors.list_with_users(status)

    def sales(self, vendor: Vendor) -> tuple[list[dict], dict]:
        """Per-listing rows and the overall totals."""
        rows = self.vendors.sales(vendor.id)
        totals = {
            "bookings": sum(r["bookings"] for r in rows),
            "tickets": sum(r["tickets"] for r in rows),
            "revenue": sum((r["revenue"] for r in rows), Decimal("0.00")),
        }
        return rows, totals
