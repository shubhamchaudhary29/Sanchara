"""FastAPI guards. Use `user: CurrentUser` for any logged-in user, `user: AdminUser` for admins."""

import uuid
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.google import GoogleAuthVerifier, GoogleVerifier
from app.auth.models import User
from app.auth.repository import UserRepository
from app.core.config import get_settings
from app.core.db import DbSession
from app.core.errors import ForbiddenError, ServiceUnavailableError, UnauthenticatedError
from app.core.tokens import decode_access_token, issued_at_us
from app.email.factory import build_mailer
from app.email.sender import Mailer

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
    if user.tokens_valid_after is not None:
        cutoff_us = int(user.tokens_valid_after.timestamp() * 1_000_000)
        if issued_at_us(claims) < cutoff_us:
            raise UnauthenticatedError("You were logged out everywhere. Please log in again.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise ForbiddenError("Only admins can do this.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def get_mailer(db: DbSession) -> Mailer:
    """The configured sender (console in dev, Gmail SMTP for real), behind the daily cap."""
    return build_mailer(db)


MailerDep = Annotated[Mailer, Depends(get_mailer)]


def get_google_verifier() -> GoogleVerifier:
    client_id = get_settings().google_client_id
    if not client_id:
        raise ServiceUnavailableError(
            "Google sign-in isn't set up on this server.", code="GOOGLE_SIGNIN_DISABLED"
        )
    return _verifier_for(client_id)


@lru_cache(maxsize=4)
def _verifier_for(client_id: str) -> GoogleVerifier:
    """One verifier (and so one HTTP session) per client id, shared by every request."""
    return GoogleAuthVerifier(client_id)


GoogleVerifierDep = Annotated[GoogleVerifier, Depends(get_google_verifier)]
