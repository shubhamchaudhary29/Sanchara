"""All SQL for users."""

import uuid
from datetime import datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import User
from app.core.errors import ConflictError

GMAIL_DOMAINS = {"gmail.com", "googlemail.com"}


def canonical_email(email: str) -> str:
    """One form per inbox. Gmail ignores dots and anything after '+', and googlemail.com is
    gmail.com, so those collapse; other providers are only lowercased."""
    email = email.strip().lower()
    local, _, domain = email.rpartition("@")
    if domain in GMAIL_DOMAINS:
        return local.split("+", 1)[0].replace(".", "") + "@gmail.com"
    return email


class UserStore(Protocol):
    def get_by_email(self, email: str) -> User | None: ...
    def get_by_canonical(self, email: str) -> User | None: ...
    def get_by_id(self, user_id: uuid.UUID) -> User | None: ...
    def create(
        self,
        *,
        name: str,
        email: str,
        password_hash: str | None,
        role: str = "user",
        google_sub: str | None = None,
    ) -> User: ...
    def get_by_google_sub(self, sub: str) -> User | None: ...
    def link_google(self, user: User, sub: str) -> None: ...


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email.strip().lower()))

    def get_by_canonical(self, email: str) -> User | None:
        """The account behind this inbox, whichever alias it was written with."""
        return self.session.scalar(
            select(User).where(User.email_canonical == canonical_email(email))
        )

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.session.get(User, user_id)

    def get_by_google_sub(self, sub: str) -> User | None:
        return self.session.scalar(select(User).where(User.google_sub == sub))

    def link_google(self, user: User, sub: str) -> None:
        user.google_sub = sub
        self.session.flush()

    def end_all_sessions(self, user: User, *, now: datetime) -> None:
        user.tokens_valid_after = now
        self.session.flush()

    def create(
        self,
        *,
        name: str,
        email: str,
        password_hash: str | None,
        role: str = "user",
        google_sub: str | None = None,
    ) -> User:
        user = User(
            name=name,
            email=email.strip().lower(),
            email_canonical=canonical_email(email),
            password_hash=password_hash,
            role=role,
            google_sub=google_sub,
        )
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
