import uuid
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status

from app.auth.dependencies import AdminUser, CurrentUser
from app.core.db import DbSession
from app.events.repository import EventRepository
from app.events.schemas import AddSeatsRequest, EventCreate, EventOut, EventPage, EventUpdate
from app.events.service import EventService
from app.vendors.dependencies import SellingVendor, VerifiedVendor
from app.vendors.listings import VendorListingService
from app.vendors.repository import VendorRepository
from app.vendors.schemas import (
    AdminVendorOut,
    AdminVendorPage,
    ReviewRequest,
    SalesReport,
    SalesRow,
    SalesTotals,
    VendorApplication,
    VendorOut,
)
from app.vendors.service import VendorService

router = APIRouter(prefix="/api", tags=["vendors"])


def _service(db: DbSession) -> VendorService:
    return VendorService(VendorRepository(db))


@router.post("/vendor/application", status_code=status.HTTP_201_CREATED, response_model=VendorOut)
def apply(body: VendorApplication, db: DbSession, user: CurrentUser) -> VendorOut:
    return VendorOut.model_validate(_service(db).apply(user, body))


@router.get("/vendor/me", response_model=VendorOut)
def my_vendor(db: DbSession, user: CurrentUser) -> VendorOut:
    return VendorOut.model_validate(_service(db).mine(user))


@router.get("/admin/vendors", response_model=AdminVendorPage)
def list_vendors(
    db: DbSession,
    _: AdminUser,
    status_: Annotated[
        Literal["pending", "verified", "rejected", "suspended"] | None, Query(alias="status")
    ] = None,
) -> AdminVendorPage:
    rows = _service(db).list_for_admin(status_)
    items = [
        AdminVendorOut.model_validate(
            {**VendorOut.model_validate(v).model_dump(), "user_name": name, "user_email": email}
        )
        for v, name, email in rows
    ]
    return AdminVendorPage(items=items, total=len(items))


@router.post("/admin/vendors/{vendor_id}/{action}", response_model=VendorOut)
def review_vendor(
    vendor_id: uuid.UUID,
    action: Literal["verify", "reject", "suspend", "reinstate"],
    db: DbSession,
    admin: AdminUser,
    body: ReviewRequest | None = None,
) -> VendorOut:
    reason = body.reason if body else None
    return VendorOut.model_validate(
        _service(db).review(vendor_id, action, reason=reason, admin=admin)
    )


def _listings(db: DbSession, vendor) -> VendorListingService:
    return VendorListingService(EventService(EventRepository(db)), vendor)


@router.post("/vendor/listings", status_code=status.HTTP_201_CREATED, response_model=EventOut)
def create_listing(body: EventCreate, db: DbSession, vendor: VerifiedVendor) -> EventOut:
    return EventOut.model_validate(_listings(db, vendor).create(body))


@router.get("/vendor/listings", response_model=EventPage)
def my_listings(
    db: DbSession,
    vendor: VerifiedVendor,
    limit: Annotated[int, Query(ge=1)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> EventPage:
    events, total, applied = _listings(db, vendor).list_mine(limit=limit, offset=offset)
    return EventPage(
        items=[EventOut.model_validate(e) for e in events],
        total=total,
        limit=applied,
        offset=offset,
    )


@router.put("/vendor/listings/{event_id}", response_model=EventOut)
def update_listing(
    event_id: uuid.UUID, body: EventUpdate, db: DbSession, vendor: VerifiedVendor
) -> EventOut:
    return EventOut.model_validate(_listings(db, vendor).update(event_id, body))


@router.post("/vendor/listings/{event_id}/add-seats", response_model=EventOut)
def add_listing_seats(
    event_id: uuid.UUID, body: AddSeatsRequest, db: DbSession, vendor: VerifiedVendor
) -> EventOut:
    return EventOut.model_validate(_listings(db, vendor).add_seats(event_id, body.seats))


@router.delete("/vendor/listings/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_listing(event_id: uuid.UUID, db: DbSession, vendor: VerifiedVendor) -> Response:
    _listings(db, vendor).delete(event_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/vendor/sales", response_model=SalesReport)
def my_sales(db: DbSession, vendor: SellingVendor) -> SalesReport:
    rows = [SalesRow(**r) for r in VendorRepository(db).sales(vendor.id)]
    totals = SalesTotals(
        bookings=sum(r.bookings for r in rows),
        tickets=sum(r.tickets for r in rows),
        revenue=sum((r.revenue for r in rows), Decimal("0.00")),
    )
    return SalesReport(items=rows, totals=totals)
