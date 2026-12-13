"""Once a booking is confirmed, the ticket is emailed: at least once, never for unconfirmed ones,
and never at the cost of the booking itself."""

import logging
import smtplib
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.bookings.confirmation import (
    ConfirmationMailer,
    ConfirmationRepository,
    get_confirmation_sender,
    send_due_confirmations,
)
from app.core.db import get_db
from app.email.quota import EmailQuotaRepository
from app.email.sender import ConsoleSender, EmailMessage, EmailSendFailed, Mailer, SmtpSender
from app.main import create_app
from app.payments.dependencies import get_gateway
from tests.test_checkout import book


class Flaky:
    """A sender that fails until told to work."""

    def __init__(self) -> None:
        self.working = False
        self.sent: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        if not self.working:
            raise EmailSendFailed("Gmail is down.")
        self.sent.append(message)


@pytest.fixture
def outbox() -> ConsoleSender:
    return ConsoleSender()


def confirmations(db: Session, sender) -> ConfirmationMailer:
    mailer = Mailer(sender, EmailQuotaRepository(db), cap=400, commit=db.flush)
    return ConfirmationMailer(ConfirmationRepository(db), mailer, commit=db.flush)


def client_for(db: Session, sender, gateway=None) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_confirmation_sender] = lambda: confirmations(db, sender).send
    if gateway is not None:
        app.dependency_overrides[get_gateway] = lambda: gateway
    return TestClient(app)


@pytest.fixture
def api(db_session: Session, outbox: ConsoleSender) -> Iterator[TestClient]:
    with client_for(db_session, outbox) as client:
        yield client


def book_seats(client: TestClient, headers: dict, event, seats: list[str], key: str | None = None):
    extra = {"Idempotency-Key": key} if key else {}
    return client.post(
        f"/api/events/{event.id}/book", json={"seats": seats}, headers={**headers, **extra}
    )


def test_booking_emails_the_ticket_to_the_booker(
    api: TestClient, outbox: ConsoleSender, make_user, make_event
) -> None:
    user, headers = make_user()
    event = make_event(
        name="Interstellar", venue="PVR Saket", category="movie", ticket_price=Decimal("300.00")
    )

    response = book_seats(api, headers, event, ["A1", "A2"])

    assert response.status_code == 201
    (mail,) = outbox.sent
    assert mail.to == user.email
    assert mail.subject == "Your show is booked: Interstellar"
    assert "PVR Saket" in mail.text
    assert "A1, A2" in mail.text
    assert "₹600" in mail.text
    assert response.json()["id"][:8].upper() in mail.text  # the booking ref


def test_a_replayed_booking_is_not_emailed_twice(
    api: TestClient, outbox: ConsoleSender, make_user, make_event
) -> None:
    _, headers = make_user()
    event = make_event(category="movie")

    first = book_seats(api, headers, event, ["B3"], key="same-key")
    again = book_seats(api, headers, event, ["B3"], key="same-key")

    assert (first.status_code, again.status_code) == (201, 200)
    assert len(outbox.sent) == 1


def test_paying_emails_the_ticket_once(
    db_session: Session, gateway, outbox: ConsoleSender, make_user, make_event
) -> None:
    _, headers = make_user()
    event = make_event(seats=10, ticket_price=Decimal("250.00"))
    with client_for(db_session, outbox, gateway) as client:
        held = book(client, headers, event).json()
        assert outbox.sent == []  # nothing for a hold waiting for payment
        payment_id, signature = gateway.pay(held["payment"]["order_id"])
        verify = {"razorpay_payment_id": payment_id, "razorpay_signature": signature}
        url = f"/api/bookings/{held['id']}/payment/verify"
        client.post(url, json=verify, headers=headers)
        client.post(url, json=verify, headers=headers)  # the browser retries

    assert len(outbox.sent) == 1
    assert "booked" in outbox.sent[0].subject


def test_a_failed_send_keeps_the_booking_and_the_sweep_retries_it(
    db_session: Session, make_user, make_event
) -> None:
    _, headers = make_user()
    event = make_event(category="movie")
    flaky = Flaky()
    with client_for(db_session, flaky) as client:
        response = book_seats(client, headers, event, ["C1"])

    assert response.status_code == 201
    assert response.json()["status"] == "confirmed"
    assert flaky.sent == []

    flaky.working = True
    sent = send_due_confirmations(
        confirmations(db_session, flaky), ConfirmationRepository(db_session), now=datetime.now(UTC)
    )

    assert sent == 1
    assert len(flaky.sent) == 1
    assert (
        send_due_confirmations(
            confirmations(db_session, flaky),
            ConfirmationRepository(db_session),
            now=datetime.now(UTC),
        )
        == 0
    )


def test_a_stale_claim_is_retried_but_a_fresh_one_is_not(
    api: TestClient, db_session: Session, outbox: ConsoleSender, make_user, make_event
) -> None:
    _, headers = make_user()
    event = make_event(category="movie")
    booking_id = book_seats(api, headers, event, ["D1"]).json()["id"]
    # Pretend a worker claimed it and crashed before sending.
    db_session.execute(
        text(
            "UPDATE bookings SET confirmation_sent_at = NULL, confirmation_claimed_at = :at "
            "WHERE id = :id"
        ),
        {"at": datetime.now(UTC) - timedelta(minutes=2), "id": booking_id},
    )
    repo = ConfirmationRepository(db_session)

    fresh = send_due_confirmations(confirmations(db_session, outbox), repo, now=datetime.now(UTC))
    later = datetime.now(UTC) + timedelta(minutes=11)
    stale = send_due_confirmations(confirmations(db_session, outbox), repo, now=later)

    assert (fresh, stale) == (0, 1)


def test_unconfirmed_bookings_are_never_mailed(
    db_session: Session, outbox: ConsoleSender, make_user, make_event
) -> None:
    _, headers = make_user()
    event = make_event(category="movie")
    with client_for(db_session, outbox) as client:
        booking_id = book_seats(client, headers, event, ["E1"]).json()["id"]
    outbox.sent.clear()
    for status in ("pending_payment", "cancelled", "expired"):
        db_session.execute(
            text(
                "UPDATE bookings SET status = :s, confirmation_sent_at = NULL, "
                "confirmation_claimed_at = NULL WHERE id = :id"
            ),
            {"s": status, "id": booking_id},
        )
        assert confirmations(db_session, outbox).send(uuid.UUID(booking_id)) is False

    assert outbox.sent == []


def test_smtp_failure_logs_mask_the_address_and_skip_the_body(
    caplog: pytest.LogCaptureFixture,
) -> None:
    class Refusing:
        def __init__(self, *args, **kwargs) -> None:
            raise smtplib.SMTPConnectError(421, b"try later")

    sender = SmtpSender(
        host="smtp.gmail.com", port=587, user="u", password="p", sender="s", smtp_factory=Refusing
    )
    with caplog.at_level(logging.WARNING, logger="sanchara.email"), pytest.raises(EmailSendFailed):
        sender.send(EmailMessage(to="shubham@gmail.com", subject="Hi", text="secret body 123456"))

    assert "shubham@gmail.com" not in caplog.text
    assert "s•••@gmail.com" in caplog.text
    assert "123456" not in caplog.text
