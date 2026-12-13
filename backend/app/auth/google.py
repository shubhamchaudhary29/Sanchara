"""Google sign-in: check a Google Identity Services ID token. Behind a Protocol, so tests
never call Google."""

from typing import NamedTuple, Protocol

from app.core.errors import AppError


class InvalidGoogleTokenError(AppError):
    status_code = 401
    code = "INVALID_GOOGLE_TOKEN"


class GoogleIdentity(NamedTuple):
    sub: str
    email: str
    email_verified: bool
    name: str
    hd: str | None  # set for Google Workspace accounts


class GoogleVerifier(Protocol):
    def verify(self, credential: str) -> GoogleIdentity: ...


class GoogleAuthVerifier:
    """The real check, with the google-auth library: signature (Google's rotating keys),
    expiry, issuer (accounts.google.com) and audience (our client id)."""

    def __init__(self, client_id: str) -> None:
        self._client_id = client_id

    def verify(self, credential: str) -> GoogleIdentity:
        from google.auth.transport.requests import Request
        from google.oauth2 import id_token

        try:
            claims = id_token.verify_oauth2_token(credential, Request(), self._client_id)
        except ValueError as exc:
            raise InvalidGoogleTokenError("That Google sign-in didn't check out.") from exc
        return GoogleIdentity(
            sub=str(claims["sub"]),
            email=str(claims.get("email", "")),
            email_verified=bool(claims.get("email_verified")),
            name=str(claims.get("name") or claims.get("email", "")).strip()[:100],
            hd=claims.get("hd"),
        )
