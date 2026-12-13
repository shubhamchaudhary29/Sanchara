"""Business rules for accounts. No FastAPI or SQL in here."""

import hashlib
import hmac
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol

from app.auth.google import GoogleIdentity, GoogleVerifier, InvalidGoogleTokenError
from app.auth.models import User
from app.auth.repository import UserStore, canonical_email
from app.auth.signup import PendingSignupStore, ThrottleStore
from app.core.errors import (
    BadRequestError,
    ConflictError,
    InvalidCredentialsError,
    TooManyRequestsError,
)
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
        user = self.users.get_by_canonical(email)  # any spelling of the same Gmail inbox
        # No user, or a Google-only user: still run bcrypt so every failure takes the same time.
        stored = user.password_hash if user and user.password_hash else _DUMMY_HASH
        password_ok = verify_password(password, stored)
        if user is None or user.password_hash is None or not password_ok:
            raise InvalidCredentialsError("Incorrect email or password.")
        return create_access_token(user.id, user.role)


CODE_LIFETIME = timedelta(minutes=10)


class InvalidCodeError(BadRequestError):
    code = "INVALID_CODE"


class CodeExpiredError(BadRequestError):
    code = "CODE_EXPIRED"


class MailerLike(Protocol):
    def send(self, message: EmailMessage, *, kind: str = "ticket") -> None: ...


def code_key(secret: str) -> bytes:
    """A key just for sign-up codes, derived from the JWT secret, so the two uses never share
    a key directly."""
    return hmac.new(secret.encode(), b"sanchara/signup-codes", hashlib.sha256).digest()


def hash_code(secret: str, email: str, code: str) -> str:
    return hmac.new(code_key(secret), f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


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
        # Always pay for bcrypt, so the response time is the same whatever the outcome.
        password_hash = hash_password(password)
        if self.pending.is_live(email, self.now()):
            # A sign-up for this address is already waiting on its code. Changing nothing and
            # sending nothing means nobody else can cancel it or use up its daily sends; the
            # real owner can use "Resend code".
            return
        now = self._claim_send(canonical_email(email))  # aliases share one limit
        if self.users.get_by_canonical(email) is not None:
            # Say nothing different to the caller; tell the real owner instead.
            self.commit()
            self.mailer.send(_account_exists(email), kind="code")
            return
        code = _new_code()
        self.pending.save(
            email=email,
            name=name.strip(),
            password_hash=password_hash,
            code_hash=hash_code(self.secret, email, code),
            expires_at=now + CODE_LIFETIME,
        )
        self.commit()  # save first, then the slow network call
        self.mailer.send(_code_mail(email, code), kind="code")

    def resend(self, *, email: str) -> None:
        email = email.strip().lower()
        # Throttled the same whether or not the address exists, and across Gmail aliases.
        now = self._claim_send(canonical_email(email))
        code = _new_code()
        has_pending = self.pending.new_code(
            email, code_hash=hash_code(self.secret, email, code), expires_at=now + CODE_LIFETIME
        )
        self.commit()
        if has_pending:
            self.mailer.send(_code_mail(email, code), kind="code")

    def verify(self, *, email: str, code: str, password: str) -> str:
        email = email.strip().lower()
        attempt = self.pending.spend_attempt(email, self.now())
        if attempt is None:
            if self.pending.exists(email):
                raise CodeExpiredError("This code has expired. Ask for a new one.")
            raise InvalidCodeError("That code isn't right. Check the email and try again.")
        code_ok = hmac.compare_digest(hash_code(self.secret, email, code), attempt.code_hash)
        # The code proves the inbox; the password proves this is who set it. Both are needed,
        # or someone who re-registered your address could make you create their account.
        password_ok = verify_password(password, attempt.password_hash)
        if not (code_ok and password_ok):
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


class GoogleLinkNotAllowedError(ConflictError):
    code = "GOOGLE_LINK_NOT_ALLOWED"


class GoogleSignInService:
    """Sign in (or up) with Google. Google has proven the email, so no code is needed."""

    def __init__(
        self,
        *,
        users: UserStore,
        pending: PendingSignupStore,
        verifier: GoogleVerifier,
        commit: Callable[[], None],
    ) -> None:
        self.users, self.pending, self.verifier, self.commit = users, pending, verifier, commit

    def sign_in(self, credential: str) -> str:
        identity = self.verifier.verify(credential)
        if not identity.email_verified:
            raise InvalidGoogleTokenError("That Google sign-in didn't check out.")
        email = identity.email.strip().lower()

        user = self.users.get_by_google_sub(identity.sub)
        if user is None:
            user = self.users.get_by_canonical(email)
            if user is not None:
                if not _may_link(user, email, identity):
                    raise GoogleLinkNotAllowedError(
                        "An account with this email already exists. Log in with your password."
                    )
                self.users.link_google(user, identity.sub)  # never changes the role
            else:
                user = self.users.create(
                    name=identity.name or email,
                    email=email,
                    password_hash=None,
                    role="user",
                    google_sub=identity.sub,
                )
        # Google proved the inbox, so any half-finished password sign-up for it is void.
        self.pending.remove(email)
        self.commit()
        return create_access_token(user.id, user.role)


def _may_link(user: User, email: str, identity: GoogleIdentity) -> bool:
    """Google is the authority for gmail.com and Workspace (hd) addresses only. Admins are
    never linked, so a Google account can't become a way into the admin panel."""
    google_owned = email.endswith("@gmail.com") or bool(identity.hd)
    return google_owned and user.role != "admin"
