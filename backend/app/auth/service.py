"""Business rules for accounts. No FastAPI or SQL in here."""

from app.auth.models import User
from app.auth.repository import UserStore
from app.core.security import hash_password


class AuthService:
    def __init__(self, users: UserStore) -> None:
        self.users = users

    def register(self, *, name: str, email: str, password: str) -> User:
        # Every new account is a normal user; admins come only from the seed command.
        return self.users.create(
            name=name.strip(), email=email, password_hash=hash_password(password), role="user"
        )
