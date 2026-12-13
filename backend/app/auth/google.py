"""Google sign-in: check a Google Identity Services ID token. Behind a Protocol, so tests
never call Google."""

from collections.abc import Callable
from typing import Any, NamedTuple, Protocol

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
    expiry, issuer (accounts.google.com) and audience (our client id).

    One transport (one HTTP session) is built up front and reused, so Google's keys are
    fetched over a kept-alive connection and its cache headers are honoured."""

    def __init__(
        self, client_id: str, *, transport_factory: Callable[[], Any] | None = None
    ) -> None:
        self._client_id = client_id
        self._transport = (transport_factory or _session_transport)()

    def verify(self, credential: str) -> GoogleIdentity:
        try:
            claims = _verify_oauth2_token(credential, self._transport, self._client_id)
        except ValueError as exc:
            raise InvalidGoogleTokenError("That Google sign-in didn't check out.") from exc
        return GoogleIdentity(
            sub=str(claims["sub"]),
            email=str(claims.get("email", "")),
            email_verified=bool(claims.get("email_verified")),
            name=str(claims.get("name") or claims.get("email", "")).strip()[:100],
            hd=claims.get("hd"),
        )


def _session_transport() -> Any:
    import requests
    from google.auth.transport.requests import Request

    return Request(session=requests.Session())


def _verify_oauth2_token(credential: str, transport: Any, audience: str) -> dict[str, Any]:
    from google.oauth2 import id_token

    return id_token.verify_oauth2_token(credential, transport, audience)
