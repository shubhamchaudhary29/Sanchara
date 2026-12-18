"""Sending mail behind a Protocol, so tests and dev never touch a real mail server."""

import logging
import smtplib
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.message import EmailMessage as MimeMessage
from typing import Protocol

from app.core.errors import ServiceUnavailableError
from app.email.quota import EmailQuotaRepository

log = logging.getLogger("sanchara.email")

SMTP_TIMEOUT_SECONDS = 10


def mask_email(address: str) -> str:
    """s•••@gmail.com: enough to tell addresses apart in a log, not enough to read."""
    name, _, domain = address.partition("@")
    return f"{name[:1]}•••@{domain}" if domain else "•••"


class EmailSendFailed(ServiceUnavailableError):
    code = "EMAIL_SEND_FAILED"


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    text: str


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class ConsoleSender:
    """Dev and test sender: keeps the mail and writes it to the log, where you can read the code."""

    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.sent.append(message)
        log.info("Email to %s: %s\n%s", message.to, message.subject, message.text)
        # Also straight to the terminal, so in dev you can read the code without log config.
        print(
            f"[email] to {message.to}: {message.subject}\n{message.text}",
            file=sys.stderr,
            flush=True,
        )


class SmtpSender:
    """Gmail (or any SMTP server) over STARTTLS on port 587."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        user: str,
        password: str,
        sender: str,
        smtp_factory: Callable[..., smtplib.SMTP] = smtplib.SMTP,
    ) -> None:
        self._host, self._port = host, port
        self._user, self._password, self._sender = user, password, sender
        self._smtp = smtp_factory

    def send(self, message: EmailMessage) -> None:
        mime = MimeMessage()
        mime["From"] = self._sender
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.text)
        try:
            with self._smtp(self._host, self._port, timeout=SMTP_TIMEOUT_SECONDS) as server:
                server.starttls()
                server.login(self._user, self._password)
                server.send_message(mime)
        except (smtplib.SMTPException, OSError) as exc:
            # No body (it can hold codes or tickets) and only a masked address in the logs.
            log.warning("Email to %s failed: %s", mask_email(message.to), type(exc).__name__)
            raise EmailSendFailed("We couldn't send the email. Please try again.") from exc


class Mailer:
    """Sends through `sender` while today's shared quota lasts (protects the Gmail limit)."""

    def __init__(
        self,
        sender: EmailSender,
        quota: EmailQuotaRepository,
        *,
        cap: int,
        commit: Callable[[], None],
        code_share: int | None = None,
    ) -> None:
        self._sender, self._quota, self._cap, self._commit = sender, quota, cap, commit
        self._code_share = cap if code_share is None else min(code_share, cap)

    def send(self, message: EmailMessage, *, kind: str = "ticket") -> None:
        """`kind="code"` for sign-up mail: it may use only `code_share` of the day, so a
        flood of sign-ups can never stop ticket emails."""
        today = datetime.now(UTC).date()
        if kind == "code" and not self._quota.reserve(today, cap=self._code_share, kind="code"):
            raise EmailSendFailed("We've sent too many sign-up emails today. Try again tomorrow.")
        if not self._quota.reserve(today, cap=self._cap):
            raise EmailSendFailed("We've hit today's email limit. Please try again tomorrow.")
        self._commit()  # count the send before the slow network call
        self._sender.send(message)
