"""Shared helpers for vendor tests."""

import pytest
from sqlalchemy.orm import Session

from app.vendors.models import Vendor


@pytest.fixture
def make_vendor(db_session: Session, make_user):
    """make_vendor(status="verified", categories=["bus"]) -> (vendor, auth headers)."""

    def _make(status: str = "verified", categories: list[str] | None = None, name="Shree Travels"):
        user, headers = make_user()
        vendor = Vendor(
            user_id=user.id,
            business_name=name,
            contact_phone="9810012345",
            categories=categories or ["bus", "train"],
            status=status,
            status_reason="Earlier reason" if status in ("rejected", "suspended") else None,
        )
        db_session.add(vendor)
        db_session.flush()
        return vendor, headers

    return _make
