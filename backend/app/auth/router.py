from fastapi import APIRouter, status
from sqlalchemy.orm import Session

from app.auth.dependencies import GoogleVerifierDep, MailerDep
from app.auth.repository import UserRepository
from app.auth.schemas import (
    CheckInboxOut,
    GoogleSignInRequest,
    LoginRequest,
    RegisterRequest,
    ResendCodeRequest,
    TokenOut,
    VerifyEmailRequest,
)
from app.auth.service import AuthService, GoogleSignInService, SignupService
from app.auth.signup import EmailThrottleRepository, PendingSignupRepository
from app.core.config import get_settings
from app.core.db import DbSession
from app.email.sender import Mailer

router = APIRouter(prefix="/api/auth", tags=["auth"])


def signup(db: Session, mailer: Mailer) -> SignupService:
    return SignupService(
        users=UserRepository(db),
        pending=PendingSignupRepository(db),
        throttle=EmailThrottleRepository(db),
        mailer=mailer,
        commit=db.commit,
        secret=get_settings().jwt_secret,
    )


@router.post("/register", status_code=status.HTTP_202_ACCEPTED, response_model=CheckInboxOut)
def register(body: RegisterRequest, db: DbSession, mailer: MailerDep) -> CheckInboxOut:
    signup(db, mailer).register(name=body.name, email=body.email, password=body.password)
    return CheckInboxOut()


@router.post("/verify-email", response_model=TokenOut)
def verify_email(body: VerifyEmailRequest, db: DbSession, mailer: MailerDep) -> TokenOut:
    return TokenOut(
        access_token=signup(db, mailer).verify(
            email=body.email, code=body.code, password=body.password
        )
    )


@router.post("/resend-code", status_code=status.HTTP_202_ACCEPTED, response_model=CheckInboxOut)
def resend_code(body: ResendCodeRequest, db: DbSession, mailer: MailerDep) -> CheckInboxOut:
    signup(db, mailer).resend(email=body.email)
    return CheckInboxOut()


@router.post("/login", response_model=TokenOut)
def login(body: LoginRequest, db: DbSession) -> TokenOut:
    token = AuthService(UserRepository(db)).login(email=body.email, password=body.password)
    return TokenOut(access_token=token)


@router.post("/google", response_model=TokenOut)
def google_sign_in(
    body: GoogleSignInRequest, db: DbSession, verifier: GoogleVerifierDep
) -> TokenOut:
    service = GoogleSignInService(
        users=UserRepository(db),
        pending=PendingSignupRepository(db),
        verifier=verifier,
        commit=db.commit,
    )
    return TokenOut(access_token=service.sign_in(body.credential))
