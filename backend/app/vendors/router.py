from fastapi import APIRouter, status

from app.auth.dependencies import CurrentUser
from app.core.db import DbSession
from app.vendors.repository import VendorRepository
from app.vendors.schemas import VendorApplication, VendorOut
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
