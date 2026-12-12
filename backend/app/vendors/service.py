"""Business rules for vendors. No FastAPI or SQL in here."""

from app.auth.models import User
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.vendors.models import Vendor
from app.vendors.repository import VendorAlreadyExists, VendorStore
from app.vendors.schemas import VendorApplication


def _exists() -> ConflictError:
    return ConflictError(
        "You've already applied. Check your vendor status instead.", code="VENDOR_EXISTS"
    )


class VendorService:
    def __init__(self, vendors: VendorStore) -> None:
        self.vendors = vendors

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
