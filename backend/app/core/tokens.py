"""JWT access tokens (HS256)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.core.config import get_settings
from app.core.errors import UnauthenticatedError

ALGORITHM = "HS256"


def create_access_token(user_id: uuid.UUID, role: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        # Microseconds too, so a log-out-everywhere in the same second still ends this token.
        "iat_us": int(now.timestamp() * 1_000_000),
        "exp": now + timedelta(minutes=settings.jwt_ttl_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise UnauthenticatedError("Your session has expired. Please log in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthenticatedError("Invalid authentication token.") from exc


def issued_at_us(claims: dict[str, Any]) -> int:
    """When the token was issued, in microseconds (older tokens only have whole-second iat)."""
    if "iat_us" in claims:
        return int(claims["iat_us"])
    return int(claims.get("iat", 0)) * 1_000_000
