"""POST /api/auth/google: sign in with a Google ID token. Google has already proven the email."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import get_google_verifier
from app.auth.google import GoogleIdentity, InvalidGoogleTokenError
from app.auth.models import User
from app.auth.repository import UserRepository
from app.core.db import get_db
from app.core.security import hash_password
from app.core.tokens import decode_access_token
from app.main import create_app


class FakeVerifier:
    """Returns whatever identity the test sets; "bad" tokens fail like a forged one would."""

    def __init__(self) -> None:
        self.identity = GoogleIdentity(
            sub="g-123", email="asha@gmail.com", email_verified=True, name="Asha Verma", hd=None
        )

    def verify(self, credential: str) -> GoogleIdentity:
        if credential == "bad":
            raise InvalidGoogleTokenError("That Google sign-in didn't check out.")
        return self.identity


@pytest.fixture
def google() -> FakeVerifier:
    return FakeVerifier()


@pytest.fixture
def api(db_session: Session, google: FakeVerifier) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_google_verifier] = lambda: google
    with TestClient(app) as client:
        yield client


def sign_in(api: TestClient, credential: str = "good"):
    return api.post("/api/auth/google", json={"credential": credential})


def user_id(response) -> str:
    return decode_access_token(response.json()["access_token"])["sub"]


def test_a_new_google_user_is_created_without_a_password(
    api: TestClient, db_session: Session
) -> None:
    response = sign_in(api)

    assert response.status_code == 200
    user = db_session.scalar(select(User).where(User.email == "asha@gmail.com"))
    assert str(user.id) == user_id(response)
    assert (user.name, user.role, user.google_sub) == ("Asha Verma", "user", "g-123")
    assert user.password_hash is None


def test_a_returning_google_user_is_found_by_their_google_id(
    api: TestClient, google: FakeVerifier
) -> None:
    first = sign_in(api)
    google.identity = google.identity._replace(email="asha.new@gmail.com")  # changed address

    again = sign_in(api)

    assert user_id(again) == user_id(first)


def test_links_an_existing_gmail_account(api: TestClient, db_session: Session) -> None:
    existing = UserRepository(db_session).create(
        name="Asha", email="Asha@Gmail.com", password_hash=hash_password("secret123")
    )

    response = sign_in(api)

    assert user_id(response) == str(existing.id)
    assert existing.google_sub == "g-123"
    login = api.post("/api/auth/login", json={"email": "asha@gmail.com", "password": "secret123"})
    assert login.status_code == 200  # their password still works too


def test_links_a_workspace_account(
    api: TestClient, db_session: Session, google: FakeVerifier
) -> None:
    existing = UserRepository(db_session).create(
        name="Ravi", email="ravi@incubyte.co", password_hash=hash_password("secret123")
    )
    google.identity = google.identity._replace(email="ravi@incubyte.co", hd="incubyte.co")

    assert user_id(sign_in(api)) == str(existing.id)


def test_will_not_link_other_addresses_or_admins(
    api: TestClient, db_session: Session, google: FakeVerifier
) -> None:
    repo = UserRepository(db_session)
    repo.create(name="Neha", email="neha@yahoo.com", password_hash=hash_password("secret123"))
    repo.create(
        name="Admin", email="boss@gmail.com", password_hash=hash_password("secret123"), role="admin"
    )

    google.identity = google.identity._replace(sub="g-1", email="neha@yahoo.com")
    not_gmail = sign_in(api)
    google.identity = google.identity._replace(sub="g-2", email="boss@gmail.com")
    admin = sign_in(api)

    assert not_gmail.status_code == admin.status_code == 409
    assert not_gmail.json()["error"]["code"] == admin.json()["error"]["code"]
    assert admin.json()["error"]["code"] == "GOOGLE_LINK_NOT_ALLOWED"


def test_an_unverified_google_email_or_a_bad_token_is_refused(
    api: TestClient, google: FakeVerifier
) -> None:
    bad = sign_in(api, "bad")
    google.identity = google.identity._replace(email_verified=False)
    unverified = sign_in(api)

    assert bad.status_code == unverified.status_code == 401
    assert bad.json()["error"]["code"] == unverified.json()["error"]["code"]
    assert bad.json()["error"]["code"] == "INVALID_GOOGLE_TOKEN"


def test_without_a_client_id_google_sign_in_is_off(db_session: Session, monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.setattr(get_settings(), "google_client_id", None)
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as client:
        response = client.post("/api/auth/google", json={"credential": "good"})

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "GOOGLE_SIGNIN_DISABLED"


def test_a_google_only_user_cannot_log_in_with_a_password(api: TestClient) -> None:
    sign_in(api)

    response = api.post(
        "/api/auth/login", json={"email": "asha@gmail.com", "password": "anything1"}
    )
    unknown = api.post(
        "/api/auth/login", json={"email": "nobody@gmail.com", "password": "anything1"}
    )

    assert response.status_code == 401
    assert response.json()["error"] == {
        **unknown.json()["error"],
        "request_id": response.json()["error"]["request_id"],
    }


def test_signing_in_with_google_drops_a_pending_password_sign_up(
    api: TestClient, db_session: Session
) -> None:
    db_session.execute(
        text(
            "INSERT INTO pending_signups (email, name, password_hash, code_hash, code_expires_at)"
            " VALUES ('asha@gmail.com', 'Squatter', 'x', 'h', now() + interval '10 minutes')"
        )
    )

    sign_in(api)

    left = db_session.execute(text("SELECT count(*) FROM pending_signups")).scalar()
    assert left == 0


def test_every_user_has_a_password_or_a_google_id(db_session: Session) -> None:
    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.execute(
            text("INSERT INTO users (id, name, email) VALUES (gen_random_uuid(), 'X', 'x@x.com')")
        )
