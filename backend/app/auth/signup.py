"""All SQL for sign-up codes: pending sign-ups and the per-address send throttle."""

import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from sqlalchemy import delete, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.auth.models import EmailThrottle, PendingSignup

MAX_GUESSES = 5
RESEND_AFTER = timedelta(seconds=60)
SENDS_PER_DAY = 5


@dataclass(frozen=True)
class Attempt:
    name: str
    password_hash: str
    code_hash: str


class PendingSignupStore(Protocol):
    def save(
        self, *, email: str, name: str, password_hash: str, code_hash: str, expires_at: datetime
    ) -> None: ...
    def new_code(self, email: str, *, code_hash: str, expires_at: datetime) -> bool: ...
    def spend_attempt(self, email: str, now: datetime) -> Attempt | None: ...
    def exists(self, email: str) -> bool: ...
    def is_live(self, email: str, now: datetime) -> bool: ...
    def remove(self, email: str) -> None: ...


class PendingSignupRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(
        self, *, email: str, name: str, password_hash: str, code_hash: str, expires_at: datetime
    ) -> None:
        """Start or restart a sign-up: a new name, password and code replace any earlier ones."""
        values = {
            "name": name,
            "password_hash": password_hash,
            "code_hash": code_hash,
            "code_expires_at": expires_at,
            "attempts": 0,
        }
        stmt = insert(PendingSignup).values(email=email, **values)
        self.session.execute(stmt.on_conflict_do_update(index_elements=["email"], set_=values))

    def new_code(self, email: str, *, code_hash: str, expires_at: datetime) -> bool:
        """Swap in a fresh code (the old one stops working). False if there's no pending sign-up."""
        row = self.session.execute(
            text(
                "UPDATE pending_signups SET code_hash = :h, code_expires_at = :exp, attempts = 0 "
                "WHERE email = :e RETURNING email"
            ),
            {"h": code_hash, "exp": expires_at, "e": email},
        ).first()
        return row is not None

    def spend_attempt(self, email: str, now: datetime) -> Attempt | None:
        """Use up one guess, if the code is still alive. One statement, so parallel guesses can't
        go past the limit. None means there's no live code to guess against."""
        row = self.session.execute(
            text(
                "UPDATE pending_signups SET attempts = attempts + 1 "
                "WHERE email = :e AND attempts < :max AND code_expires_at > :now "
                "RETURNING name, password_hash, code_hash"
            ),
            {"e": email, "max": MAX_GUESSES, "now": now},
        ).first()
        return Attempt(row.name, row.password_hash, row.code_hash) if row else None

    def exists(self, email: str) -> bool:
        return self.session.get(PendingSignup, email) is not None

    def is_live(self, email: str, now: datetime) -> bool:
        """A sign-up whose code can still be used (not expired, guesses left)."""
        row = self.session.get(PendingSignup, email)
        return row is not None and row.code_expires_at > now and row.attempts < MAX_GUESSES

    def remove(self, email: str) -> None:
        self.session.execute(delete(PendingSignup).where(PendingSignup.email == email))


class ThrottleStore(Protocol):
    def claim(self, email: str, now: datetime) -> int | None: ...


class EmailThrottleRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def claim(self, email: str, now: datetime) -> int | None:
        """Take this address's next send slot. Returns None if it's free, or how many seconds
        to wait: 60 s between sends, and at most 5 a (UTC) day."""
        today = now.date()
        row = self.session.execute(
            text(
                "INSERT INTO email_throttle (email, last_sent_at, sends_on, sends_today) "
                "VALUES (:e, :now, :today, 1) "
                "ON CONFLICT (email) DO UPDATE SET "
                "  last_sent_at = :now, sends_on = :today, "
                "  sends_today = CASE WHEN email_throttle.sends_on = :today "
                "                     THEN email_throttle.sends_today + 1 ELSE 1 END "
                "WHERE email_throttle.last_sent_at <= :now - make_interval(secs => :gap) "
                "  AND (email_throttle.sends_on <> :today "
                "       OR email_throttle.sends_today < :per_day) "
                "RETURNING sends_today"
            ),
            {
                "e": email,
                "now": now,
                "today": today,
                "gap": RESEND_AFTER.total_seconds(),
                "per_day": SENDS_PER_DAY,
            },
        ).first()
        if row is not None:
            return None
        current = self.session.scalar(select(EmailThrottle).where(EmailThrottle.email == email))
        if current.sends_on == today and current.sends_today >= SENDS_PER_DAY:
            tomorrow = datetime.combine(today + timedelta(days=1), datetime.min.time(), UTC)
            return math.ceil((tomorrow - now).total_seconds())
        return max(1, math.ceil((current.last_sent_at + RESEND_AFTER - now).total_seconds()))
