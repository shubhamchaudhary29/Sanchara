"""POST /api/auth/register."""

import uuid

from fastapi.testclient import TestClient

from app.auth.models import User
from app.auth.service import AuthService
from app.core.security import verify_password

VALID = {"name": "Asha Verma", "email": "Asha@Example.com", "password": "secret123"}


def test_register_creates_a_user_and_never_returns_the_hash(client: TestClient) -> None:
    response = client.post("/api/auth/register", json=VALID)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "asha@example.com"
    assert body["name"] == "Asha Verma"
    assert body["role"] == "user"
    assert uuid.UUID(body["id"])
    assert "password" not in response.text
    assert "password_hash" not in body


def test_register_with_an_existing_email_returns_409(client: TestClient) -> None:
    client.post("/api/auth/register", json=VALID)

    response = client.post("/api/auth/register", json={**VALID, "email": "ASHA@example.com"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EMAIL_TAKEN"


def test_register_ignores_a_role_field_in_the_body(client: TestClient) -> None:
    response = client.post("/api/auth/register", json={**VALID, "role": "admin"})

    assert response.status_code == 201
    assert response.json()["role"] == "user"


def test_register_rejects_an_invalid_email(client: TestClient) -> None:
    response = client.post("/api/auth/register", json={**VALID, "email": "not-an-email"})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "email"


def test_register_rejects_a_password_shorter_than_8_characters(client: TestClient) -> None:
    response = client.post("/api/auth/register", json={**VALID, "password": "short"})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "password"


class FakeUserStore:
    """In-memory stand-in, to test the service without a database."""

    def __init__(self) -> None:
        self.created: list[User] = []

    def get_by_email(self, email: str) -> User | None:
        return next((u for u in self.created if u.email == email.lower()), None)

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return None

    def create(self, *, name: str, email: str, password_hash: str, role: str = "user") -> User:
        user = User(id=uuid.uuid4(), name=name, email=email.lower(), password_hash=password_hash)
        user.role = role
        self.created.append(user)
        return user


def test_service_hashes_the_password_and_always_creates_a_normal_user() -> None:
    store = FakeUserStore()

    user = AuthService(store).register(name="Asha", email="a@example.com", password="secret123")

    assert user.role == "user"
    assert user.password_hash != "secret123"
    assert verify_password("secret123", user.password_hash)
