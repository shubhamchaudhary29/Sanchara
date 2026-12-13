"""A line break in a listing could break every ticket email after it (TB-86).

SMTP refuses a Subject with a line break (that's what stops header injection), but the error
wasn't the expected EmailSendFailed: the claim was never released, every retry spent a slot of
the daily email allowance, and the retry loop stopped for every ticket after it.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.bookings.confirmation import (
    ConfirmationMailer,
    Ticket,
    send_due_confirmations,
    ticket_email,
)
from app.email.sender import EmailMessage
from app.events.schemas import EventUpdate
from tests.conftest import event_payload


@pytest.mark.parametrize("field", ["name", "venue", "origin", "destination", "operator"])
def test_listing_text_with_a_line_break_is_refused(
    client: TestClient, admin_headers: dict, field: str
) -> None:
    body = event_payload(
        category="flight",
        origin="Delhi",
        destination="Goa",
        operator="IndiGo",
        arrives_at=(datetime.now(UTC) + timedelta(days=30, hours=2)).isoformat(),
    )
    body[field] = "QP 1128\r\nBcc: everyone@example.com"

    response = client.post("/api/events", json=body, headers=admin_headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == field


def test_an_edit_cannot_add_a_line_break_either() -> None:
    with pytest.raises(ValidationError):
        EventUpdate(name="Fine\nnot fine")


def ticket(name: str = "QP 1128") -> Ticket:
    return Ticket(
        booking_id=uuid.uuid4(),
        email="asha@example.com",
        user_name="Asha",
        event_name=name,
        venue="Delhi (DEL)",
        category="flight",
        starts_at=datetime.now(UTC) + timedelta(days=1),
        origin="Delhi",
        destination="Goa",
        tickets=1,
        seat_labels=["1A"],
        total=Decimal("4980.00"),
    )


def test_the_ticket_subject_never_has_a_line_break() -> None:
    """Rows written before the validation existed still can't inject headers."""
    message = ticket_email(ticket("QP 1128\r\nBcc: everyone@example.com"))

    assert "\n" not in message.subject and "\r" not in message.subject


class FakeRepo:
    def __init__(self, tickets: dict) -> None:
        self.tickets, self.released, self.sent = tickets, [], []

    def claim(self, booking_id, now):
        return self.tickets.get(booking_id)

    def release(self, booking_id) -> None:
        self.released.append(booking_id)

    def mark_sent(self, booking_id, now) -> None:
        self.sent.append(booking_id)

    def due(self, now, limit):
        return list(self.tickets)


class ChokesOnFirst:
    """Raises something unexpected for the first ticket only."""

    def __init__(self, bad_id) -> None:
        self.bad_id, self.delivered = bad_id, []

    def send(self, message: EmailMessage, *, kind: str = "ticket") -> None:
        if message.text.find(str(self.bad_id)[:8].upper()) >= 0:
            raise ValueError("Header values may not contain linefeed")
        self.delivered.append(message)


def test_one_bad_ticket_is_released_and_the_rest_still_go_out() -> None:
    bad, good = ticket(), ticket()
    repo = FakeRepo({bad.booking_id: bad, good.booking_id: good})
    mailer = ChokesOnFirst(bad.booking_id)
    confirmations = ConfirmationMailer(repo, mailer, commit=lambda: None)

    sent = send_due_confirmations(confirmations, repo, now=datetime.now(UTC))

    assert sent == 1
    assert repo.released == [bad.booking_id]
    assert repo.sent == [good.booking_id]
