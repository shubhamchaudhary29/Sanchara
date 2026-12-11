"""The logged-in and admin guards that protect every non-auth endpoint."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth.dependencies import AdminUser, CurrentUser
from app.auth.repository import UserRepository
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import hash_password
from app.core.tokens import create_access_token
from app.main import create_app


@pytest.fixture
def guarded(db_session: Session) -> Iterator[TestClient]:
    app = create_app()

    @app.get("/_test/me")
    def me(user: CurrentUser) -> dict:
        return {"email": user.email}

    @app.get("/_test/admin")
    def admin_only(user: AdminUser) -> dict:
        return {"email": user.email}

    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as client:
        yield client


def make_user(db_session: Session, role: str = "user") -> tuple[str, str]:
    user = UserRepository(db_session).create(
        name="Test",
        email=f"{role}-{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("secret123"),
        role=role,
    )
    return user.email, create_access_token(user.id, user.role)


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_a_valid_token_reaches_the_route_as_that_user(guarded: TestClient, db_session) -> None:
    email, token = make_user(db_session)

    response = guarded.get("/_test/me", headers=bearer(token))

    assert response.status_code == 200
    assert response.json() == {"email": email}


def test_missing_token_returns_401(guarded: TestClient) -> None:
    response = guarded.get("/_test/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_expired_token_returns_401(guarded: TestClient, db_session) -> None:
    user = UserRepository(db_session).create(name="Old", email="old@example.com", password_hash="x")
    past = datetime.now(UTC) - timedelta(minutes=5)
    token = jwt.encode(
        {"sub": str(user.id), "role": "user", "exp": past}, get_settings().jwt_secret, "HS256"
    )

    response = guarded.get("/_test/me", headers=bearer(token))

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_tampered_token_returns_401(guarded: TestClient, db_session) -> None:
    _, token = make_user(db_session)
    forged = jwt.encode(jwt.decode(token, options={"verify_signature": False}), "wrong-key")

    response = guarded.get("/_test/me", headers=bearer(forged))

    assert response.status_code == 401


def test_token_for_a_user_that_no_longer_exists_returns_401(guarded: TestClient) -> None:
    token = create_access_token(uuid.uuid4(), "admin")

    response = guarded.get("/_test/admin", headers=bearer(token))

    assert response.status_code == 401


def test_a_normal_user_on_an_admin_route_gets_403(guarded: TestClient, db_session) -> None:
    _, token = make_user(db_session, role="user")

    response = guarded.get("/_test/admin", headers=bearer(token))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_an_admin_reaches_admin_routes(guarded: TestClient, db_session) -> None:
    email, token = make_user(db_session, role="admin")

    response = guarded.get("/_test/admin", headers=bearer(token))

    assert response.status_code == 200
    assert response.json() == {"email": email}
