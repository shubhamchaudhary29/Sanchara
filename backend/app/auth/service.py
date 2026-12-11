"""Business rules for accounts. No FastAPI or SQL in here."""

from app.auth.models import User
from app.auth.repository import UserStore
from app.core.errors import InvalidCredentialsError
from app.core.security import hash_password, verify_password
from app.core.tokens import create_access_token

# Checked when the email is unknown, so both failure paths take the same time.
_DUMMY_HASH = hash_password("timing-equaliser")


class AuthService:
    def __init__(self, users: UserStore) -> None:
        self.users = users

    def register(self, *, name: str, email: str, password: str) -> User:
        # Every new account is a normal user; admins come only from the seed command.
        return self.users.create(
            name=name.strip(), email=email, password_hash=hash_password(password), role="user"
        )

    def login(self, *, email: str, password: str) -> str:
        """Return an access token, or raise the same error for any bad email/password pair."""
        user = self.users.get_by_email(email)
        password_ok = verify_password(password, user.password_hash if user else _DUMMY_HASH)
        if user is None or not password_ok:
            raise InvalidCredentialsError("Incorrect email or password.")
        return create_access_token(user.id, user.role)
