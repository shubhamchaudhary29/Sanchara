"""A vendor's own listings. Same rules as admin listings, plus ownership and approved categories."""

import uuid

from app.core.errors import DomainValidationError
from app.core.paging import cap_page_size
from app.events.models import Event
from app.events.schemas import EventCreate, EventUpdate
from app.events.service import EventService
from app.vendors.models import Vendor


class VendorListingService:
    def __init__(self, events: EventService, vendor: Vendor) -> None:
        self.events = events
        self.vendor = vendor

    def _require_approved(self, category: str) -> None:
        if category not in self.vendor.categories:
            approved = ", ".join(self.vendor.categories)
            raise DomainValidationError(
                f"You're approved to sell {approved}, not {category}.",
                details=[{"field": "category", "message": f"Choose one of: {approved}."}],
            )

    def create(self, data: EventCreate) -> Event:
        self._require_approved(data.category)
        return self.events.create(data, vendor_id=self.vendor.id)

    def list_mine(self, *, limit: int, offset: int) -> tuple[list[Event], int, int]:
        limit = cap_page_size(limit)
        events, total = self.events.events.list_for_vendor(
            self.vendor.id, limit=limit, offset=offset
        )
        return events, total, limit

    def update(self, event_id: uuid.UUID, data: EventUpdate) -> Event:
        if data.category is not None:
            self._require_approved(data.category)
        return self.events.update(event_id, data, vendor_id=self.vendor.id)

    def add_seats(self, event_id: uuid.UUID, seats: int) -> Event:
        return self.events.add_seats(event_id, seats, vendor_id=self.vendor.id)

    def delete(self, event_id: uuid.UUID) -> None:
        self.events.delete(event_id, vendor_id=self.vendor.id)
