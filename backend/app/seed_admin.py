"""Create the first admin account. Usage: python -m app.seed_admin

Reads ADMIN_EMAIL, ADMIN_PASSWORD and ADMIN_NAME from the environment. Safe to run more than once.
"""

import os

from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.repository import UserRepository
from app.core.security import hash_password

MIN_ADMIN_PASSWORD = 12
EXAMPLE_PASSWORDS = {"change-me-admin"}


def check_admin_password(password: str) -> None:
    """Refuse an admin password that's short or copied from .env.example."""
    if len(password.encode()) > 72:
        raise SystemExit("ADMIN_PASSWORD must be at most 72 bytes (bcrypt's limit).")
    if len(password) < MIN_ADMIN_PASSWORD or password in EXAMPLE_PASSWORDS:
        raise SystemExit(
            f"ADMIN_PASSWORD must be at least {MIN_ADMIN_PASSWORD} characters and not the "
            "example value."
        )


def seed_admin(session: Session, *, email: str, password: str, name: str = "Admin") -> User:
    repo = UserRepository(session)
    existing = repo.get_by_email(email)
    if existing is not None:
        return existing
    return repo.create(name=name, email=email, password_hash=hash_password(password), role="admin")


def main() -> None:
    from sqlalchemy.orm import sessionmaker

    from app.core.db import get_engine

    email = os.environ["ADMIN_EMAIL"]
    password = os.environ["ADMIN_PASSWORD"]
    check_admin_password(password)
    name = os.environ.get("ADMIN_NAME", "Admin")
    with sessionmaker(bind=get_engine())() as session:
        admin = seed_admin(session, email=email, password=password, name=name)
        session.commit()
        print(f"Admin ready: {admin.email}")


if __name__ == "__main__":
    main()
