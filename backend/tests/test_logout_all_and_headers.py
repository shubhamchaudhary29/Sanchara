"""Log out everywhere, security headers, and docs only when asked for (TB-89)."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth.repository import UserRepository
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import hash_password
from app.main import create_app


@pytest.fixture
def api(db_session: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as client:
        yield client


def log_in(api: TestClient) -> dict[str, str]:
    token = api.post(
        "/api/auth/login", json={"email": "asha@example.com", "password": "secret123"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_logout_everywhere_ends_older_sessions_but_a_new_login_works(
    api: TestClient, db_session: Session
) -> None:
    UserRepository(db_session).create(
        name="Asha", email="asha@example.com", password_hash=hash_password("secret123")
    )
    phone, laptop = log_in(api), log_in(api)

    response = api.post("/api/auth/logout-all", headers=laptop)

    assert response.status_code == 204
    for old in (phone, laptop):
        mine = api.get("/api/bookings/me", headers=old)
        assert mine.status_code == 401
    fresh = log_in(api)
    assert api.get("/api/bookings/me", headers=fresh).status_code == 200


def test_logout_everywhere_needs_a_login(api: TestClient) -> None:
    assert api.post("/api/auth/logout-all").status_code == 401


def test_api_responses_carry_security_headers(api: TestClient) -> None:
    response = api.get("/api/health")

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_auth_responses_are_never_cached(api: TestClient) -> None:
    response = api.post("/api/auth/login", json={"email": "x@example.com", "password": "nope1234"})

    assert response.headers["Cache-Control"] == "no-store"


def test_docs_are_served_only_when_exposed(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()

    monkeypatch.setattr(settings, "expose_docs", False)
    with TestClient(create_app()) as hidden:
        assert hidden.get("/docs").status_code == 404
        assert hidden.get("/openapi.json").status_code == 404

    monkeypatch.setattr(settings, "expose_docs", True)
    with TestClient(create_app()) as shown:
        assert shown.get("/openapi.json").status_code == 200
