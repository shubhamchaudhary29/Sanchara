"""The Google verifier reuses one HTTP session for Google's keys (TB-92).

A fresh transport per sign-in refetched Google's signing keys every time; one reused session
lets google-auth's cache and the connection pool do their job.
"""

import pytest

from app.auth import google
from app.auth.dependencies import get_google_verifier
from app.core.config import get_settings


def test_the_verifier_builds_its_transport_once(monkeypatch: pytest.MonkeyPatch) -> None:
    built: list[object] = []

    def transport():
        built.append(object())
        return built[-1]

    seen: list[object] = []

    def fake_verify(credential, request, audience):
        seen.append(request)
        return {"sub": "g-1", "email": "asha@gmail.com", "email_verified": True, "name": "Asha"}

    monkeypatch.setattr(google, "_verify_oauth2_token", fake_verify)
    verifier = google.GoogleAuthVerifier("client-id", transport_factory=transport)

    verifier.verify("a")
    verifier.verify("b")

    assert len(built) == 1
    assert seen[0] is seen[1]


def test_the_same_verifier_is_reused_across_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "google_client_id", "client-id")

    assert get_google_verifier() is get_google_verifier()
