"""Guards for vendor routes. Status is read from the database on every request."""

from typing import Annotated

from fastapi import Depends

from app.auth.dependencies import CurrentUser
from app.core.db import DbSession
from app.core.errors import ForbiddenError
from app.vendors.models import Vendor
from app.vendors.repository import VendorRepository


def require_verified_vendor(db: DbSession, user: CurrentUser) -> Vendor:
    vendor = VendorRepository(db).for_user(user.id)
    if vendor is None or vendor.status != "verified":
        raise ForbiddenError(
            "Only verified vendors can do this.",
            code="VENDOR_NOT_VERIFIED",
            details={"status": vendor.status if vendor else None},
        )
    return vendor


VerifiedVendor = Annotated[Vendor, Depends(require_verified_vendor)]


def require_selling_vendor(db: DbSession, user: CurrentUser) -> Vendor:
    """A vendor that sells or has sold: verified, or suspended (read-only)."""
    vendor = VendorRepository(db).for_user(user.id)
    if vendor is None or vendor.status not in ("verified", "suspended"):
        raise ForbiddenError(
            "Only verified vendors can do this.",
            code="VENDOR_NOT_VERIFIED",
            details={"status": vendor.status if vendor else None},
        )
    return vendor


SellingVendor = Annotated[Vendor, Depends(require_selling_vendor)]
