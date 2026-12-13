"""Business rules for accounts. No FastAPI or SQL in here."""

import hashlib
import hmac
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol

from app.auth.models import User
from app.auth.repository import UserStore
from app.auth.signup import PendingSignupStore, ThrottleStore
from app.core.errors import BadRequestError, InvalidCredentialsError, TooManyRequestsError
from app.core.security import hash_password, verify_password
from app.core.tokens import create_access_token
from app.email.sender import EmailMessage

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


CODE_LIFETIME = timedelta(minutes=10)


class InvalidCodeError(BadRequestError):
    code = "INVALID_CODE"


class CodeExpiredError(BadRequestError):
    code = "CODE_EXPIRED"


class MailerLike(Protocol):
    def send(self, message: EmailMessage) -> None: ...


def hash_code(secret: str, email: str, code: str) -> str:
    return hmac.new(secret.encode(), f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


class SignupService:
    """Sign-up with an emailed 6-digit code. Nothing becomes a User until the code is right."""

    def __init__(
        self,
        *,
        users: UserStore,
        pending: PendingSignupStore,
        throttle: ThrottleStore,
        mailer: MailerLike,
        commit: Callable[[], None],
        secret: str,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.users, self.pending, self.throttle = users, pending, throttle
        self.mailer, self.commit, self.secret, self.now = mailer, commit, secret, now

    def register(self, *, name: str, email: str, password: str) -> None:
        email = email.strip().lower()
        now = self._claim_send(email)
        if self.users.get_by_email(email) is not None:
            # Say nothing different to the caller; tell the real owner instead.
            self.commit()
            self.mailer.send(_account_exists(email))
            return
        code = _new_code()
        self.pending.save(
            email=email,
            name=name.strip(),
            password_hash=hash_password(password),
            code_hash=hash_code(self.secret, email, code),
            expires_at=now + CODE_LIFETIME,
        )
        self.commit()  # save first, then the slow network call
        self.mailer.send(_code_mail(email, code))

    def resend(self, *, email: str) -> None:
        email = email.strip().lower()
        now = self._claim_send(email)  # throttled the same whether or not the address exists
        code = _new_code()
        has_pending = self.pending.new_code(
            email, code_hash=hash_code(self.secret, email, code), expires_at=now + CODE_LIFETIME
        )
        self.commit()
        if has_pending:
            self.mailer.send(_code_mail(email, code))

    def verify(self, *, email: str, code: str) -> str:
        email = email.strip().lower()
        attempt = self.pending.spend_attempt(email, self.now())
        if attempt is None:
            if self.pending.exists(email):
                raise CodeExpiredError("This code has expired. Ask for a new one.")
            raise InvalidCodeError("That code isn't right. Check the email and try again.")
        if not hmac.compare_digest(hash_code(self.secret, email, code), attempt.code_hash):
            self.commit()  # keep the used-up guess even though we raise
            raise InvalidCodeError("That code isn't right. Check the email and try again.")
        user = self.users.create(
            name=attempt.name, email=email, password_hash=attempt.password_hash, role="user"
        )
        self.pending.remove(email)
        self.commit()
        return create_access_token(user.id, user.role)

    def _claim_send(self, email: str) -> datetime:
        now = self.now()
        wait = self.throttle.claim(email, now)
        if wait is not None:
            raise TooManyRequestsError(
                "Please wait a moment before asking for another email.",
                code="TOO_SOON",
                details={"retry_after": wait},
            )
        return now


def _new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _code_mail(email: str, code: str) -> EmailMessage:
    return EmailMessage(
        to=email,
        subject=f"{code} is your Sanchara code",
        text=(
            f"Your Sanchara code is {code}.\n\n"
            "It works for 10 minutes. If you didn't try to sign up, you can ignore this email."
        ),
    )


def _account_exists(email: str) -> EmailMessage:
    return EmailMessage(
        to=email,
        subject="You already have a Sanchara account",
        text=(
            "Someone tried to sign up to Sanchara with this email, but you already have an "
            "account.\n\nJust log in. If you've forgotten your password or it wasn't you, "
            "you can ignore this email."
        ),
    )
