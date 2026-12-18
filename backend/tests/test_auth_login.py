"""POST /api/auth/login."""

import time

import jwt
from fastapi.testclient import TestClient

from app.core.config import get_settings

USER = {"name": "Asha", "email": "asha@example.com", "password": "secret123"}


def register(client: TestClient) -> dict:
    """A verified account, created directly: sign-up now needs an emailed code."""
    from app.auth.repository import UserRepository
    from app.core.db import get_db
    from app.core.security import hash_password

    db = client.app.dependency_overrides[get_db]()
    user = UserRepository(db).create(
        name=USER["name"], email=USER["email"], password_hash=hash_password(USER["password"])
    )
    return {"id": str(user.id)}


def test_valid_login_returns_a_signed_token_for_that_user(client: TestClient) -> None:
    user = register(client)

    response = client.post(
        "/api/auth/login", json={"email": "Asha@Example.com", "password": "secret123"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    claims = jwt.decode(body["access_token"], get_settings().jwt_secret, algorithms=["HS256"])
    assert claims["sub"] == user["id"]
    assert claims["role"] == "user"
    days_left = (claims["exp"] - time.time()) / 86400
    assert 6.99 < days_left <= 7  # you stay logged in for a week


def test_wrong_password_returns_401(client: TestClient) -> None:
    register(client)

    response = client.post("/api/auth/login", json={"email": USER["email"], "password": "nope1234"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_unknown_email_gets_exactly_the_same_error_as_a_wrong_password(client: TestClient) -> None:
    register(client)

    wrong_password = client.post(
        "/api/auth/login", json={"email": USER["email"], "password": "nope1234"}
    )
    unknown_email = client.post(
        "/api/auth/login", json={"email": "ghost@example.com", "password": "nope1234"}
    )

    assert unknown_email.status_code == wrong_password.status_code == 401
    assert unknown_email.json()["error"]["code"] == wrong_password.json()["error"]["code"]
    assert unknown_email.json()["error"]["message"] == wrong_password.json()["error"]["message"]
