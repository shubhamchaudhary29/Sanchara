"""All SQL for vendors."""

import uuid
from datetime import datetime
from typing import Protocol

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import User
from app.vendors.models import Vendor


class VendorAlreadyExists(Exception):
    """This user already has a vendor row."""


class VendorStore(Protocol):
    def for_user(self, user_id: uuid.UUID) -> Vendor | None: ...
    def add(self, vendor: Vendor) -> Vendor: ...
    def reapply(
        self, vendor_id: uuid.UUID, *, business_name: str, contact_phone: str, categories: list[str]
    ) -> Vendor | None: ...
    def get(self, vendor_id: uuid.UUID) -> Vendor | None: ...
    def move(
        self,
        vendor_id: uuid.UUID,
        *,
        from_status: str,
        to_status: str,
        reason: str | None,
        reviewer: uuid.UUID,
        now: datetime,
    ) -> Vendor | None: ...
    def list_with_users(self, status: str | None) -> list[tuple[Vendor, str, str]]: ...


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

    def get(self, vendor_id: uuid.UUID) -> Vendor | None:
        return self.session.get(Vendor, vendor_id)

    def move(
        self,
        vendor_id: uuid.UUID,
        *,
        from_status: str,
        to_status: str,
        reason: str | None,
        reviewer: uuid.UUID,
        now: datetime,
    ) -> Vendor | None:
        """Change status only if it is still `from_status`, so two admins can't both act."""
        moved = self.session.scalar(
            update(Vendor)
            .where(Vendor.id == vendor_id, Vendor.status == from_status)
            .values(status=to_status, status_reason=reason, reviewed_by=reviewer, reviewed_at=now)
            .returning(Vendor.id)
            .execution_options(synchronize_session=False)
        )
        self.session.expire_all()
        return self.session.get(Vendor, moved) if moved else None

    def list_with_users(self, status: str | None) -> list[tuple[Vendor, str, str]]:
        query = (
            select(Vendor, User.name, User.email)
            .join(User, User.id == Vendor.user_id)
            .order_by(Vendor.created_at)
        )
        if status:
            query = query.where(Vendor.status == status)
        return [tuple(row) for row in self.session.execute(query)]
