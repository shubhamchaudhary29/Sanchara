"""FastAPI guards. Use `user: CurrentUser` for any logged-in user, `user: AdminUser` for admins."""

import uuid
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.google import GoogleAuthVerifier, GoogleVerifier
from app.auth.models import User
from app.auth.repository import UserRepository
from app.core.config import get_settings
from app.core.db import DbSession
from app.core.errors import ForbiddenError, ServiceUnavailableError, UnauthenticatedError
from app.core.tokens import decode_access_token
from app.email.quota import EmailQuotaRepository
from app.email.sender import ConsoleSender, EmailSender, EmailSendFailed, Mailer, SmtpSender

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise UnauthenticatedError("Please log in to continue.")
    claims = decode_access_token(credentials.credentials)
    try:
        user_id = uuid.UUID(str(claims.get("sub")))
    except ValueError as exc:
        raise UnauthenticatedError("Invalid authentication token.") from exc
    # Reload from the database every time, so a deleted user's token stops working.
    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise UnauthenticatedError("Invalid authentication token.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise ForbiddenError("Only admins can do this.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def get_mailer(db: DbSession) -> Mailer:
    """The configured sender (console in dev, Gmail SMTP for real), behind the daily cap."""
    settings = get_settings()
    if settings.email_provider == "smtp":
        if not (settings.smtp_user and settings.smtp_password):
            raise EmailSendFailed("Email isn't set up on this server (SMTP_USER/SMTP_PASSWORD).")
        sender: EmailSender = SmtpSender(
            host=settings.smtp_host,
            port=settings.smtp_port,
            user=settings.smtp_user,
            password=settings.smtp_password,
            sender=settings.email_from or f"Sanchara <{settings.smtp_user}>",
        )
    else:
        sender = ConsoleSender()
    return Mailer(sender, EmailQuotaRepository(db), cap=settings.email_daily_cap, commit=db.commit)


MailerDep = Annotated[Mailer, Depends(get_mailer)]


def get_google_verifier() -> GoogleVerifier:
    client_id = get_settings().google_client_id
    if not client_id:
        raise ServiceUnavailableError(
            "Google sign-in isn't set up on this server.", code="GOOGLE_SIGNIN_DISABLED"
        )
    return GoogleAuthVerifier(client_id)


GoogleVerifierDep = Annotated[GoogleVerifier, Depends(get_google_verifier)]
