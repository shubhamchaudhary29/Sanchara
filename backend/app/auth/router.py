from fastapi import APIRouter, status

from app.auth.repository import UserRepository
from app.auth.schemas import RegisterRequest, UserOut
from app.auth.service import AuthService
from app.core.db import DbSession

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserOut)
def register(body: RegisterRequest, db: DbSession) -> UserOut:
    user = AuthService(UserRepository(db)).register(
        name=body.name, email=body.email, password=body.password
    )
    return UserOut.model_validate(user)
