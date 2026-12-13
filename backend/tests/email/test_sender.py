"""Sending mail: a console sender for dev, Gmail SMTP for real, and a daily cap shared by all."""

import logging
import smtplib
import threading
from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.email.quota import EmailQuotaRepository
from app.email.sender import (
    ConsoleSender,
    EmailMessage,
    EmailSendFailed,
    Mailer,
    SmtpSender,
)
from tests.conftest import TEST_DATABASE_URL

HELLO = EmailMessage(
    to="asha@example.com", subject="Your Sanchara code", text="Your code is 123456."
)


def test_console_sender_records_and_logs_the_mail(caplog: pytest.LogCaptureFixture) -> None:
    sender = ConsoleSender()

    with caplog.at_level(logging.INFO, logger="sanchara.email"):
        sender.send(HELLO)

    assert sender.sent == [HELLO]
    assert "asha@example.com" in caplog.text
    assert "123456" in caplog.text  # in dev, the code is read from the log


class FakeSMTP:
    """Stands in for smtplib.SMTP; records what a real server would see."""

    instances: list["FakeSMTP"] = []
    fail_with: Exception | None = None

    def __init__(self, host: str, port: int, timeout: float) -> None:
        self.host, self.port, self.timeout = host, port, timeout
        self.calls: list[tuple] = []
        FakeSMTP.instances.append(self)

    def __enter__(self) -> "FakeSMTP":
        return self

    def __exit__(self, *exc: object) -> None:
        self.calls.append(("quit",))

    def starttls(self) -> None:
        self.calls.append(("starttls",))

    def login(self, user: str, password: str) -> None:
        if FakeSMTP.fail_with:
            raise FakeSMTP.fail_with
        self.calls.append(("login", user, password))

    def send_message(self, message) -> None:
        self.calls.append(
            ("send", message["From"], message["To"], message["Subject"], message.get_content())
        )


@pytest.fixture
def fake_smtp():
    FakeSMTP.instances = []
    FakeSMTP.fail_with = None
    return FakeSMTP


def gmail(fake_smtp) -> SmtpSender:
    return SmtpSender(
        host="smtp.gmail.com",
        port=587,
        user="shubham@gmail.com",
        password="app-password",
        sender="Sanchara <shubham@gmail.com>",
        smtp_factory=fake_smtp,
    )


def test_smtp_sender_uses_starttls_logs_in_and_sends_with_a_timeout(fake_smtp) -> None:
    gmail(fake_smtp).send(HELLO)

    (server,) = fake_smtp.instances
    assert (server.host, server.port, server.timeout) == ("smtp.gmail.com", 587, 10)
    assert server.calls[:2] == [("starttls",), ("login", "shubham@gmail.com", "app-password")]
    _, sent_from, to, subject, body = server.calls[2]
    assert (sent_from, to, subject) == ("Sanchara <shubham@gmail.com>", HELLO.to, HELLO.subject)
    assert "123456" in body


def test_smtp_failure_becomes_email_send_failed(fake_smtp) -> None:
    fake_smtp.fail_with = smtplib.SMTPAuthenticationError(535, b"bad app password")

    with pytest.raises(EmailSendFailed) as caught:
        gmail(fake_smtp).send(HELLO)

    assert caught.value.status_code == 503
    assert caught.value.code == "EMAIL_SEND_FAILED"


def test_daily_cap_stops_reserving_once_reached(db_session: Session) -> None:
    quota = EmailQuotaRepository(db_session)
    today, tomorrow = date(2027, 1, 28), date(2027, 1, 29)

    assert [quota.reserve(today, cap=2) for _ in range(3)] == [True, True, False]
    assert quota.reserve(tomorrow, cap=2) is True  # a new day starts again


def test_mailer_refuses_to_send_past_the_cap(db_session: Session) -> None:
    sender = ConsoleSender()
    mailer = Mailer(sender, EmailQuotaRepository(db_session), cap=1, commit=db_session.flush)

    mailer.send(HELLO)
    with pytest.raises(EmailSendFailed):
        mailer.send(HELLO)

    assert len(sender.sent) == 1


def test_daily_cap_holds_under_parallel_sends(committed_db) -> None:
    engine = create_engine(TEST_DATABASE_URL, pool_size=20, max_overflow=0)
    start = threading.Barrier(20)
    granted: list[bool] = []
    lock = threading.Lock()

    def one() -> None:
        with Session(engine) as session:
            start.wait()
            ok = EmailQuotaRepository(session).reserve(date(2027, 1, 28), cap=5)
            session.commit()
            with lock:
                granted.append(ok)

    threads = [threading.Thread(target=one) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    engine.dispose()

    assert granted.count(True) == 5


def test_sign_up_codes_cannot_use_up_the_whole_allowance(db_session: Session) -> None:
    """Codes get at most `code_share` of the day; ticket emails always have the rest."""
    sender = ConsoleSender()
    mailer = Mailer(
        sender, EmailQuotaRepository(db_session), cap=3, code_share=2, commit=db_session.flush
    )

    mailer.send(HELLO, kind="code")
    mailer.send(HELLO, kind="code")
    with pytest.raises(EmailSendFailed):
        mailer.send(HELLO, kind="code")
    mailer.send(HELLO, kind="ticket")  # still goes out

    assert len(sender.sent) == 3
