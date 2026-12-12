"""A vendor's own listings. Same rules as admin listings, plus ownership and approved categories."""

from app.core.errors import DomainValidationError
from app.events.models import Event
from app.events.schemas import EventCreate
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
