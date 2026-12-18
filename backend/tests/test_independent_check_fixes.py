"""Fixes from the independent check of the v2.5 security work (TB-94)."""

import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.auth import service as auth_service
from app.auth.dependencies import get_google_verifier, get_mailer
from app.auth.google import GoogleIdentity
from app.auth.models import User
from app.auth.repository import UserRepository
from app.bookings.models import Booking
from app.bookings.repository import BookingRepository
from app.bookings.service import BookingService
from app.core.config import Settings
from app.core.db import get_db
from app.core.security import hash_password
from app.email.quota import EmailQuotaRepository
from app.email.sender import ConsoleSender, Mailer
from app.events.models import Event
from app.events.repository import EventRepository
from app.main import create_app
from tests.conftest import TEST_DATABASE_URL


class FakeGoogle:
    identity = GoogleIdentity(
        sub="g-asha", email="asha@gmail.com", email_verified=True, name="Asha", hd=None
    )

    def verify(self, credential: str) -> GoogleIdentity:
        return self.identity


@pytest.fixture
def app(db_session: Session):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_google_verifier] = lambda: FakeGoogle()
    return app


def client_from(app, ip: str) -> TestClient:
    return TestClient(app, client=(ip, 50000))


def a_user(db: Session, email: str = "bob@example.com") -> str:
    UserRepository(db).create(name="Bob", email=email, password_hash=hash_password("secret123"))
    return email


# --- 1. one attacker can't lock everyone else out ---


def test_wrong_logins_from_one_ip_do_not_lock_the_owner_out(app, db_session: Session) -> None:
    email = a_user(db_session)
    attacker, owner = client_from(app, "203.0.113.9"), client_from(app, "198.51.100.7")
    login = {"email": email, "password": "not-it-123"}

    tries = [attacker.post("/api/auth/login", json=login).status_code for _ in range(11)]
    mine = owner.post("/api/auth/login", json={"email": email, "password": "secret123"})

    assert tries[:10] == [401] * 10 and tries[10] == 429  # the attacker is slowed down
    assert mine.status_code == 200  # but the owner still gets in


# --- 2. Gmail aliases at login and Google sign-in ---


def test_google_sign_in_finds_a_gmail_account_written_another_way(app, db_session: Session) -> None:
    UserRepository(db_session).create(
        name="Asha", email="a.sha@gmail.com", password_hash=hash_password("secret123")
    )

    with client_from(app, "192.0.2.1") as client:
        response = client.post("/api/auth/google", json={"credential": "x"})

    assert response.status_code == 200  # linked, not 409 EMAIL_TAKEN


def test_login_accepts_any_spelling_of_the_same_gmail(app, db_session: Session) -> None:
    UserRepository(db_session).create(
        name="Asha", email="a.sha@gmail.com", password_hash=hash_password("secret123")
    )

    with client_from(app, "192.0.2.2") as client:
        response = client.post(
            "/api/auth/login", json={"email": "Asha+x@googlemail.com", "password": "secret123"}
        )

    assert response.status_code == 200


# --- 3 and 4. sign-up: same timing, and a live pending sign-up can't be overwritten ---


@pytest.fixture
def outbox() -> ConsoleSender:
    return ConsoleSender()


@pytest.fixture
def api(app, db_session: Session, outbox: ConsoleSender) -> Iterator[TestClient]:
    app.dependency_overrides[get_mailer] = lambda: Mailer(
        outbox, EmailQuotaRepository(db_session), cap=400, commit=db_session.flush
    )
    with client_from(app, "192.0.2.3") as client:
        yield client


def test_register_for_an_existing_account_still_runs_bcrypt(
    api: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Otherwise an existing address answers ~200 ms faster than a new one."""
    a_user(db_session, "asha@example.com")
    calls: list[str] = []
    real = auth_service.hash_password
    monkeypatch.setattr(auth_service, "hash_password", lambda p: calls.append(p) or real(p))

    api.post(
        "/api/auth/register",
        json={"name": "A", "email": "asha@example.com", "password": "secret123"},
    )

    assert len(calls) == 1


def test_a_live_pending_sign_up_is_not_overwritten_or_re_sent(
    api: TestClient, db_session: Session, outbox: ConsoleSender
) -> None:
    from sqlalchemy import text

    first = {"name": "Asha", "email": "asha@example.com", "password": "secret123"}
    api.post("/api/auth/register", json=first)
    db_session.execute(
        text("UPDATE email_throttle SET last_sent_at = last_sent_at - interval '2 minutes'")
    )

    again = api.post("/api/auth/register", json={**first, "password": "attacker-pw"})

    assert again.status_code == 202
    assert len(outbox.sent) == 1  # no new code, so no send spent
    sends = db_session.execute(text("SELECT sends_today FROM email_throttle")).scalar()
    assert sends == 1


# --- 5. a replay at the hold cap gets the original booking ---


def test_a_parallel_replay_at_the_hold_cap_returns_the_original(committed_db) -> None:
    engine = create_engine(TEST_DATABASE_URL, pool_size=4, max_overflow=0)
    factory = sessionmaker(bind=engine)
    now = datetime.now(UTC)
    with factory() as s:
        user = User(name="Asha", email="asha@example.com", password_hash="x")
        events = [
            Event(
                code=f"CAP-{i}",
                name=f"Show {i}",
                venue="Hall",
                category="movie",
                starts_at=now + timedelta(days=1),
                ticket_price=Decimal("100.00"),
                seats_available=10,
                seat_capacity=10,
            )
            for i in range(3)
        ]
        s.add_all([user, *events])
        s.commit()
        user_id, ids = user.id, [e.id for e in events]
        service = BookingService(EventRepository(s), BookingRepository(s))
        for event_id in ids[:2]:  # two holds already
            service.book(
                user_id=user_id,
                event_id=event_id,
                tickets=1,
                hold_until=now + timedelta(minutes=10),
            )
        s.commit()

    start = threading.Barrier(2)
    results: list[object] = []
    lock = threading.Lock()

    def third_hold() -> None:
        with factory() as s:
            svc = BookingService(EventRepository(s), BookingRepository(s))
            start.wait()
            try:
                booking, _ = svc.book(
                    user_id=user_id,
                    event_id=ids[2],
                    tickets=1,
                    idempotency_key="same-key",
                    hold_until=now + timedelta(minutes=10),
                )
                s.commit()
                outcome = booking.id
            except Exception as exc:  # noqa: BLE001
                s.rollback()
                outcome = getattr(exc, "code", type(exc).__name__)
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=third_hold) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    with factory() as s:
        holds = s.query(Booking).filter(Booking.user_id == user_id).count()
    engine.dispose()

    assert results[0] == results[1]  # both callers get the same booking back
    assert holds == 3


# --- 6 and 7. docs off by default; seed_admin and long passwords ---


def test_api_docs_are_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "c" * 40)
    monkeypatch.delenv("EXPOSE_DOCS", raising=False)

    assert Settings(_env_file=None).expose_docs is False


def test_seed_admin_refuses_a_password_over_72_bytes() -> None:
    from app.seed_admin import check_admin_password

    with pytest.raises(SystemExit):
        check_admin_password("é" * 40)  # 40 characters, 80 bytes
