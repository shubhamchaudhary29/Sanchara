from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser, GoogleVerifierDep, MailerDep
from app.auth.repository import UserRepository, canonical_email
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
from app.core.ratelimit import RateLimitRepository, enforce
from app.email.sender import Mailer

router = APIRouter(prefix="/api/auth", tags=["auth"])


WINDOW = timedelta(minutes=15)
LOGIN_FAILURES_PER_EMAIL = 10  # per email and IP
LOGIN_FAILURES_PER_EMAIL_ANY_IP = 100
ATTEMPTS_PER_IP = 30
SIGNUP_EMAILS_PER_IP = 10  # register + resend, per hour


def client_ip(request: Request) -> str:
    """The socket peer. Behind a reverse proxy this would come from a header it sets."""
    return request.client.host if request.client else "unknown"


def _limit_signup_emails(db: Session, request: Request) -> None:
    enforce(
        db,
        f"signup:ip:{client_ip(request)}",
        limit=SIGNUP_EMAILS_PER_IP,
        window=timedelta(hours=1),
    )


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
def register(
    body: RegisterRequest, request: Request, db: DbSession, mailer: MailerDep
) -> CheckInboxOut:
    _limit_signup_emails(db, request)
    signup(db, mailer).register(name=body.name, email=body.email, password=body.password)
    return CheckInboxOut()


@router.post("/verify-email", response_model=TokenOut)
def verify_email(
    body: VerifyEmailRequest, request: Request, db: DbSession, mailer: MailerDep
) -> TokenOut:
    enforce(db, f"verify:ip:{client_ip(request)}", limit=ATTEMPTS_PER_IP, window=WINDOW)
    return TokenOut(
        access_token=signup(db, mailer).verify(
            email=body.email, code=body.code, password=body.password
        )
    )


@router.post("/resend-code", status_code=status.HTTP_202_ACCEPTED, response_model=CheckInboxOut)
def resend_code(
    body: ResendCodeRequest, request: Request, db: DbSession, mailer: MailerDep
) -> CheckInboxOut:
    _limit_signup_emails(db, request)
    signup(db, mailer).resend(email=body.email)
    return CheckInboxOut()


@router.post("/login", response_model=TokenOut)
def login(body: LoginRequest, request: Request, db: DbSession) -> TokenOut:
    now = datetime.now(UTC)
    ip = client_ip(request)
    who = canonical_email(body.email)
    enforce(db, f"login:ip:{ip}", limit=ATTEMPTS_PER_IP, window=WINDOW, now=now)
    # Failures count per email *and* IP, so one attacker can't lock the owner out; a much
    # higher email-only ceiling still stops a guessing spree spread over many IPs. Both are
    # counted up front (parallel guesses can't slip past) and a success takes its hits back.
    pair_key, email_key = f"login:email-ip:{who}:{ip}", f"login:email:{who}"
    enforce(db, pair_key, limit=LOGIN_FAILURES_PER_EMAIL, window=WINDOW, now=now)
    enforce(db, email_key, limit=LOGIN_FAILURES_PER_EMAIL_ANY_IP, window=WINDOW, now=now)
    token = AuthService(UserRepository(db)).login(email=body.email, password=body.password)
    limits = RateLimitRepository(db)
    limits.undo(pair_key, window=WINDOW, now=now)
    limits.undo(email_key, window=WINDOW, now=now)
    return TokenOut(access_token=token)


@router.post("/google", response_model=TokenOut)
def google_sign_in(
    body: GoogleSignInRequest, request: Request, db: DbSession, verifier: GoogleVerifierDep
) -> TokenOut:
    enforce(db, f"google:ip:{client_ip(request)}", limit=ATTEMPTS_PER_IP, window=WINDOW)
    service = GoogleSignInService(
        users=UserRepository(db),
        pending=PendingSignupRepository(db),
        verifier=verifier,
        commit=db.commit,
    )
    return TokenOut(access_token=service.sign_in(body.credential))


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_everywhere(user: CurrentUser, db: DbSession) -> None:
    """End every session of this account, on every device. Logging in again works as normal."""
    UserRepository(db).end_all_sessions(user, now=datetime.now(UTC))
