"""Creating accounts in the service. The HTTP sign-up flow is in test_auth_signup.py."""

import uuid

from app.auth.models import User
from app.auth.service import AuthService
from app.core.security import verify_password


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
