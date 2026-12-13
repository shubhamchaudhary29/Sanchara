"""One person can't sit on seats across many shows, or multiply themselves with Gmail aliases."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth.dependencies import get_mailer
from app.auth.repository import UserRepository, canonical_email
from app.core.db import get_db
from app.core.errors import ConflictError
from app.email.quota import EmailQuotaRepository
from app.email.sender import ConsoleSender, Mailer
from app.main import create_app
from tests.test_checkout import book

# --- unpaid holds ---


def test_a_fourth_unpaid_hold_across_shows_is_refused(
    pay_client: TestClient, user_headers: dict, make_event
) -> None:
    events = [make_event(code=f"SHOW-{i}", seats=10) for i in range(4)]

    held = [book(pay_client, user_headers, e).status_code for e in events[:3]]
    fourth = book(pay_client, user_headers, events[3])

    assert held == [201, 201, 201]
    assert fourth.status_code == 409
    assert fourth.json()["error"]["code"] == "TOO_MANY_HOLDS"


# --- Gmail aliases ---


@pytest.mark.parametrize(
    ("email", "canonical"),
    [
        ("A.Sha+promo@Gmail.com", "asha@gmail.com"),
        ("a.sha@googlemail.com", "asha@gmail.com"),
        ("asha+x@example.com", "asha+x@example.com"),  # other providers: just lowercased
        ("Ravi.K@Example.com", "ravi.k@example.com"),
    ],
)
def test_canonical_email(email: str, canonical: str) -> None:
    assert canonical_email(email) == canonical


def test_one_gmail_inbox_is_one_account(db_session: Session) -> None:
    repo = UserRepository(db_session)
    repo.create(name="Asha", email="asha@gmail.com", password_hash="x")

    with pytest.raises(ConflictError):
        repo.create(name="Also Asha", email="a.sha+2@gmail.com", password_hash="x")


@pytest.fixture
def outbox() -> ConsoleSender:
    return ConsoleSender()


@pytest.fixture
def api(db_session: Session, outbox: ConsoleSender) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_mailer] = lambda: Mailer(
        outbox, EmailQuotaRepository(db_session), cap=400, commit=db_session.flush
    )
    with TestClient(app) as client:
        yield client


def test_signing_up_with_an_alias_of_an_existing_gmail_sends_the_notice(
    api: TestClient, db_session: Session, outbox: ConsoleSender
) -> None:
    UserRepository(db_session).create(name="Asha", email="asha@gmail.com", password_hash="x")

    response = api.post(
        "/api/auth/register",
        json={"name": "Asha", "email": "a.sha+promo@googlemail.com", "password": "secret123"},
    )

    assert response.status_code == 202
    assert "already have an account" in outbox.sent[0].text.lower()


def test_gmail_aliases_share_one_resend_limit(api: TestClient) -> None:
    first = api.post(
        "/api/auth/register",
        json={"name": "Asha", "email": "a.sha@gmail.com", "password": "secret123"},
    )
    second = api.post(
        "/api/auth/register",
        json={"name": "Asha", "email": "asha+again@gmail.com", "password": "secret123"},
    )

    assert first.status_code == 202
    assert second.status_code == 429
