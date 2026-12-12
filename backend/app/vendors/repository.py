"""All SQL for vendors."""

import uuid
from typing import Protocol

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.vendors.models import Vendor


class VendorAlreadyExists(Exception):
    """This user already has a vendor row."""


class VendorStore(Protocol):
    def for_user(self, user_id: uuid.UUID) -> Vendor | None: ...
    def add(self, vendor: Vendor) -> Vendor: ...
    def reapply(
        self, vendor_id: uuid.UUID, *, business_name: str, contact_phone: str, categories: list[str]
    ) -> Vendor | None: ...


class VendorRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def for_user(self, user_id: uuid.UUID) -> Vendor | None:
        return self.session.scalar(select(Vendor).where(Vendor.user_id == user_id))

    def add(self, vendor: Vendor) -> Vendor:
        try:
            with self.session.begin_nested():
                self.session.add(vendor)
                self.session.flush()
        except IntegrityError as exc:
            if "uq_vendors_user_id" in str(exc.orig):
                raise VendorAlreadyExists from exc
            raise
        self.session.refresh(vendor)
        return vendor

    def reapply(
        self, vendor_id: uuid.UUID, *, business_name: str, contact_phone: str, categories: list[str]
    ) -> Vendor | None:
        """Rejected → pending with new details, in one guarded statement."""
        changed = self.session.scalar(
            update(Vendor)
            .where(Vendor.id == vendor_id, Vendor.status == "rejected")
            .values(
                status="pending",
                status_reason=None,
                reviewed_by=None,
                reviewed_at=None,
                business_name=business_name,
                contact_phone=contact_phone,
                categories=categories,
            )
            .returning(Vendor.id)
            .execution_options(synchronize_session=False)
        )
        self.session.expire_all()
        return self.session.get(Vendor, changed) if changed else None
