"""Sign-up with an emailed code: no account exists until the inbox is proven."""

import re
import threading
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from app.auth.dependencies import get_mailer
from app.auth.models import User
from app.auth.signup import PendingSignupRepository
from app.core.db import get_db
from app.email.quota import EmailQuotaRepository
from app.email.sender import ConsoleSender, EmailMessage, EmailSendFailed, Mailer
from app.main import create_app
from tests.conftest import TEST_DATABASE_URL

ASHA = {"name": "Asha Verma", "email": "Asha@Example.com", "password": "secret123"}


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


def code_in(message: EmailMessage) -> str:
    return re.search(r"\b(\d{6})\b", message.text).group(1)


def users_named(db: Session, email: str) -> int:
    return db.scalar(select(func.count()).select_from(User).where(User.email == email))


def age_last_send(db: Session, seconds: int = 61) -> None:
    """Pretend the last code went out a while ago, so the resend wait is over."""
    db.execute(
        text("UPDATE email_throttle SET last_sent_at = last_sent_at - make_interval(secs => :s)"),
        {"s": seconds},
    )


# --- register ---


def test_register_emails_a_code_and_creates_no_user_yet(
    api: TestClient, db_session: Session, outbox: ConsoleSender
) -> None:
    response = api.post("/api/auth/register", json=ASHA)

    assert response.status_code == 202
    assert response.json() == {"status": "check_inbox"}
    assert users_named(db_session, "asha@example.com") == 0
    (mail,) = outbox.sent
    assert mail.to == "asha@example.com"
    assert re.search(r"\b\d{6}\b", mail.text)
    assert "secret123" not in mail.text


def test_register_for_an_existing_account_sends_a_notice_and_looks_the_same(
    api: TestClient, outbox: ConsoleSender, make_user
) -> None:
    user, _ = make_user()

    response = api.post("/api/auth/register", json={**ASHA, "email": user.email})

    assert response.status_code == 202
    assert response.json() == {"status": "check_inbox"}
    (mail,) = outbox.sent
    assert "already have an account" in mail.text.lower()
    assert not re.search(r"\b\d{6}\b", mail.text)


def test_register_still_validates_email_and_password(api: TestClient) -> None:
    bad_email = api.post("/api/auth/register", json={**ASHA, "email": "not-an-email"})
    short = api.post("/api/auth/register", json={**ASHA, "password": "short"})

    assert bad_email.status_code == short.status_code == 422
    assert bad_email.json()["error"]["details"][0]["field"] == "email"
    assert short.json()["error"]["details"][0]["field"] == "password"


# --- verify ---


def test_the_right_code_creates_the_user_and_logs_them_in(
    api: TestClient, db_session: Session, outbox: ConsoleSender
) -> None:
    api.post("/api/auth/register", json={**ASHA, "role": "admin"})

    response = api.post(
        "/api/auth/verify-email",
        json={
            "email": "asha@example.com",
            "code": code_in(outbox.sent[0]),
            "password": ASHA["password"],
        },
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    user = db_session.scalar(select(User).where(User.email == "asha@example.com"))
    assert user.name == "Asha Verma"
    assert user.role == "user"  # a role in the body is ignored
    login = api.post("/api/auth/login", json={"email": ASHA["email"], "password": "secret123"})
    assert login.status_code == 200
    again = api.post(
        "/api/auth/verify-email",
        json={
            "email": "asha@example.com",
            "code": code_in(outbox.sent[0]),
            "password": ASHA["password"],
        },
    )
    assert again.json()["error"]["code"] == "INVALID_CODE"  # the code is used up


def test_a_wrong_code_and_an_unknown_email_get_the_same_error(
    api: TestClient, outbox: ConsoleSender
) -> None:
    api.post("/api/auth/register", json=ASHA)
    right = code_in(outbox.sent[0])
    wrong = "000000" if right != "000000" else "111111"

    wrong_code = api.post(
        "/api/auth/verify-email",
        json={"email": ASHA["email"], "code": wrong, "password": ASHA["password"]},
    )
    unknown = api.post(
        "/api/auth/verify-email",
        json={"email": "ghost@example.com", "code": wrong, "password": ASHA["password"]},
    )

    assert wrong_code.status_code == unknown.status_code == 400
    assert wrong_code.json()["error"]["code"] == unknown.json()["error"]["code"] == "INVALID_CODE"


def test_an_expired_code_is_refused(
    api: TestClient, db_session: Session, outbox: ConsoleSender
) -> None:
    api.post("/api/auth/register", json=ASHA)
    db_session.execute(
        text("UPDATE pending_signups SET code_expires_at = now() - interval '1 second'")
    )

    response = api.post(
        "/api/auth/verify-email",
        json={
            "email": ASHA["email"],
            "code": code_in(outbox.sent[0]),
            "password": ASHA["password"],
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "CODE_EXPIRED"


def test_five_wrong_guesses_kill_the_code(api: TestClient, outbox: ConsoleSender) -> None:
    api.post("/api/auth/register", json=ASHA)
    right = code_in(outbox.sent[0])
    wrong = "000000" if right != "000000" else "111111"

    for _ in range(5):
        api.post(
            "/api/auth/verify-email",
            json={"email": ASHA["email"], "code": wrong, "password": ASHA["password"]},
        )
    response = api.post(
        "/api/auth/verify-email",
        json={"email": ASHA["email"], "code": right, "password": ASHA["password"]},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "CODE_EXPIRED"


def test_a_code_must_be_six_digits(api: TestClient) -> None:
    response = api.post(
        "/api/auth/verify-email",
        json={"email": ASHA["email"], "code": "12ab", "password": ASHA["password"]},
    )

    assert response.status_code == 422


def test_guesses_are_counted_atomically_under_parallel_requests(committed_db) -> None:
    with committed_db() as s:
        s.execute(
            text(
                "INSERT INTO pending_signups"
                " (email, name, password_hash, code_hash, code_expires_at) VALUES"
                " ('rush@example.com', 'Rush', 'x', 'h', now() + interval '10 minutes')"
            )
        )
        s.commit()
    engine = create_engine(TEST_DATABASE_URL, pool_size=20, max_overflow=0)
    start = threading.Barrier(20)
    allowed: list[bool] = []
    lock = threading.Lock()

    def guess() -> None:
        with Session(engine) as session:
            start.wait()
            row = PendingSignupRepository(session).spend_attempt(
                "rush@example.com", datetime.now(UTC)
            )
            session.commit()
            with lock:
                allowed.append(row is not None)

    threads = [threading.Thread(target=guess) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    engine.dispose()

    assert allowed.count(True) == 5


# --- resend and throttling ---


def test_resend_waits_60_seconds_even_for_unknown_emails(
    api: TestClient, outbox: ConsoleSender
) -> None:
    api.post("/api/auth/register", json=ASHA)

    known = api.post("/api/auth/resend-code", json={"email": ASHA["email"]})
    first_unknown = api.post("/api/auth/resend-code", json={"email": "ghost@example.com"})
    second_unknown = api.post("/api/auth/resend-code", json={"email": "ghost@example.com"})

    assert known.status_code == second_unknown.status_code == 429
    assert known.json()["error"]["code"] == second_unknown.json()["error"]["code"] == "TOO_SOON"
    assert 0 < known.json()["error"]["details"]["retry_after"] <= 60
    assert first_unknown.status_code == 202
    assert len(outbox.sent) == 1  # nothing ever goes to an unknown address


def test_a_resent_code_replaces_the_old_one(
    api: TestClient, db_session: Session, outbox: ConsoleSender
) -> None:
    api.post("/api/auth/register", json=ASHA)
    age_last_send(db_session)

    response = api.post("/api/auth/resend-code", json={"email": ASHA["email"]})

    assert response.status_code == 202
    old, new = code_in(outbox.sent[0]), code_in(outbox.sent[1])
    if old != new:
        stale = api.post(
            "/api/auth/verify-email",
            json={"email": ASHA["email"], "code": old, "password": ASHA["password"]},
        )
        assert stale.json()["error"]["code"] == "INVALID_CODE"
    fresh = api.post(
        "/api/auth/verify-email",
        json={"email": ASHA["email"], "code": new, "password": ASHA["password"]},
    )
    assert fresh.status_code == 200


def test_at_most_five_codes_a_day(api: TestClient, db_session: Session) -> None:
    api.post("/api/auth/register", json=ASHA)
    db_session.execute(text("UPDATE email_throttle SET sends_today = 5"))
    age_last_send(db_session)

    response = api.post("/api/auth/resend-code", json={"email": ASHA["email"]})

    assert response.status_code == 429
    assert response.json()["error"]["details"]["retry_after"] > 60  # wait for tomorrow


def test_registering_again_after_the_code_lapsed_replaces_the_password(
    api: TestClient, db_session: Session, outbox: ConsoleSender
) -> None:
    api.post("/api/auth/register", json={**ASHA, "password": "first-pass"})
    age_last_send(db_session)
    # Only once the first code has lapsed may a new sign-up replace it (TB-94).
    db_session.execute(text("UPDATE pending_signups SET code_expires_at = now() - interval '1 s'"))
    api.post("/api/auth/register", json={**ASHA, "password": "second-pass"})

    api.post(
        "/api/auth/verify-email",
        json={"email": ASHA["email"], "code": code_in(outbox.sent[1]), "password": "second-pass"},
    )

    first = api.post("/api/auth/login", json={"email": ASHA["email"], "password": "first-pass"})
    second = api.post("/api/auth/login", json={"email": ASHA["email"], "password": "second-pass"})
    assert (first.status_code, second.status_code) == (401, 200)


def test_a_failed_send_returns_503(db_session: Session) -> None:
    class Broken:
        def send(self, message: EmailMessage) -> None:
            raise EmailSendFailed("Gmail said no.")

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_mailer] = lambda: Mailer(
        Broken(), EmailQuotaRepository(db_session), cap=400, commit=db_session.flush
    )
    with TestClient(app) as client:
        response = client.post("/api/auth/register", json=ASHA)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "EMAIL_SEND_FAILED"


# --- login ---


def test_a_pending_signup_cannot_log_in(api: TestClient) -> None:
    api.post("/api/auth/register", json=ASHA)

    response = api.post("/api/auth/login", json={"email": ASHA["email"], "password": "secret123"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


# --- hijacking (TB-83) ---


def test_someone_who_re_registers_your_address_cannot_set_your_password(
    api: TestClient, db_session: Session, outbox: ConsoleSender
) -> None:
    """Asha signs up; an attacker re-registers her address with their own password; Asha
    then types the newest code from her inbox. No account may end up with the attacker's
    password."""
    api.post("/api/auth/register", json=ASHA)
    age_last_send(db_session)
    api.post("/api/auth/register", json={**ASHA, "password": "attacker-pass"})

    # Since TB-94 the attacker's re-register changes nothing: Asha's code and password work.
    asha = api.post(
        "/api/auth/verify-email",
        json={
            "email": ASHA["email"],
            "code": code_in(outbox.sent[0]),
            "password": ASHA["password"],
        },
    )

    assert asha.status_code == 200
    assert len(outbox.sent) == 1  # and no extra email was sent
    attacker = api.post(
        "/api/auth/login", json={"email": ASHA["email"], "password": "attacker-pass"}
    )
    assert attacker.status_code == 401


def test_the_right_code_with_the_wrong_password_counts_as_a_guess(
    api: TestClient, outbox: ConsoleSender
) -> None:
    api.post("/api/auth/register", json=ASHA)
    right = code_in(outbox.sent[0])

    for _ in range(5):
        api.post(
            "/api/auth/verify-email",
            json={"email": ASHA["email"], "code": right, "password": "not-my-password"},
        )
    response = api.post(
        "/api/auth/verify-email",
        json={"email": ASHA["email"], "code": right, "password": ASHA["password"]},
    )

    assert response.json()["error"]["code"] == "CODE_EXPIRED"


# --- sign-up spam (TB-85) ---


def test_register_and_resend_are_limited_per_ip(api: TestClient) -> None:
    """10 sign-up emails an hour from one address; register and resend share the count."""
    results = [
        api.post("/api/auth/register", json={**ASHA, "email": f"spam{i}@example.com"}).status_code
        for i in range(9)
    ]
    results.append(
        api.post("/api/auth/resend-code", json={"email": "other@example.com"}).status_code
    )
    blocked = api.post("/api/auth/register", json={**ASHA, "email": "spam-last@example.com"})

    assert results == [202] * 10
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "TOO_MANY_ATTEMPTS"


def test_sign_up_codes_are_sent_as_codes(db_session: Session) -> None:
    """The sign-up flow tells the mailer these are codes, so they count against the code share."""
    kinds: list[str] = []

    class Recording:
        def send(self, message: EmailMessage, *, kind: str = "ticket") -> None:
            kinds.append(kind)

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_mailer] = lambda: Recording()
    with TestClient(app) as client:
        client.post("/api/auth/register", json=ASHA)

    assert kinds == ["code"]


# --- long passwords (TB-87) ---


def test_a_password_over_72_bytes_is_a_422_not_a_500(api: TestClient) -> None:
    """bcrypt only takes 72 bytes; 60 'é' is 120 bytes but only 60 characters."""
    response = api.post("/api/auth/register", json={**ASHA, "password": "é" * 60})

    assert response.status_code == 422
    detail = response.json()["error"]["details"][0]
    assert detail["field"] == "password"
    assert "72" in detail["message"]


def test_a_very_long_password_at_login_is_the_usual_401(api: TestClient) -> None:
    response = api.post("/api/auth/login", json={"email": ASHA["email"], "password": "é" * 60})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"
