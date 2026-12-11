"""All SQL for users."""

import uuid
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import User
from app.core.errors import ConflictError


class UserStore(Protocol):
    def get_by_email(self, email: str) -> User | None: ...
    def get_by_id(self, user_id: uuid.UUID) -> User | None: ...
    def create(self, *, name: str, email: str, password_hash: str, role: str = "user") -> User: ...


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email.strip().lower()))

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.session.get(User, user_id)

    def create(self, *, name: str, email: str, password_hash: str, role: str = "user") -> User:
        user = User(name=name, email=email.strip().lower(), password_hash=password_hash, role=role)
        try:
            # A savepoint, so a duplicate rolls back only this insert.
            with self.session.begin_nested():
                self.session.add(user)
                self.session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "An account with this email already exists.", code="EMAIL_TAKEN"
            ) from exc
        return user
