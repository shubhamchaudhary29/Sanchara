"""Rate limits on the doors attackers knock on: login, verify-email and Google sign-in."""

import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.auth.dependencies import get_google_verifier
from app.auth.google import InvalidGoogleTokenError
from app.core.db import get_db
from app.core.ratelimit import RateLimitRepository, forget_old_windows
from app.main import create_app
from tests.conftest import TEST_DATABASE_URL


class RejectingGoogle:
    def verify(self, credential: str):
        raise InvalidGoogleTokenError("no")


@pytest.fixture
def api(db_session: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_google_verifier] = lambda: RejectingGoogle()
    with TestClient(app) as client:
        yield client


def a_user(db: Session) -> str:
    """A user whose password really is secret123."""
    from app.auth.repository import UserRepository
    from app.core.security import hash_password

    UserRepository(db).create(
        name="Asha", email="asha@example.com", password_hash=hash_password("secret123")
    )
    return "asha@example.com"


def login(api: TestClient, email: str, password: str = "wrong-pass"):
    return api.post("/api/auth/login", json={"email": email, "password": password})


def test_ten_failed_logins_for_one_email_then_429_with_a_wait(
    api: TestClient, db_session: Session
) -> None:
    email = a_user(db_session)

    failures = [login(api, email).status_code for _ in range(10)]
    blocked = login(api, email, "secret123")  # even the right password must wait

    assert failures == [401] * 10
    assert blocked.status_code == 429
    error = blocked.json()["error"]
    assert error["code"] == "TOO_MANY_ATTEMPTS"
    assert 0 < error["details"]["retry_after"] <= 15 * 60
    assert blocked.headers["Retry-After"] == str(error["details"]["retry_after"])


def test_successful_logins_do_not_count_towards_the_email_limit(
    api: TestClient, db_session: Session
) -> None:
    email = a_user(db_session)

    results = [login(api, email, "secret123").status_code for _ in range(12)]

    assert results == [200] * 12


def test_thirty_login_attempts_per_ip_across_emails(api: TestClient) -> None:
    results = [login(api, f"guess{i}@example.com").status_code for i in range(31)]

    assert results[:30] == [401] * 30
    assert results[30] == 429


def test_verify_email_is_limited_per_ip(api: TestClient) -> None:
    body = {"email": "ghost@example.com", "code": "123456", "password": "secret123"}

    results = [api.post("/api/auth/verify-email", json=body).status_code for _ in range(31)]

    assert results[:30] == [400] * 30
    assert results[30] == 429


def test_google_sign_in_is_limited_per_ip(api: TestClient) -> None:
    results = [
        api.post("/api/auth/google", json={"credential": "x"}).status_code for _ in range(31)
    ]

    assert results[:30] == [401] * 30
    assert results[30] == 429


def test_the_limit_holds_under_parallel_requests(committed_db) -> None:
    engine = create_engine(TEST_DATABASE_URL, pool_size=20, max_overflow=0)
    start = threading.Barrier(20)
    allowed: list[bool] = []
    lock = threading.Lock()
    now = datetime.now(UTC)

    def one() -> None:
        with Session(engine) as session:
            start.wait()
            wait = RateLimitRepository(session).hit(
                "login:email:rush@example.com", limit=5, window=timedelta(minutes=15), now=now
            )
            session.commit()
            with lock:
                allowed.append(wait is None)

    threads = [threading.Thread(target=one) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    engine.dispose()

    assert allowed.count(True) == 5


def test_old_windows_are_cleaned_up(db_session: Session) -> None:
    repo = RateLimitRepository(db_session)
    now = datetime.now(UTC)
    repo.hit("old", limit=5, window=timedelta(minutes=15), now=now - timedelta(days=2))
    repo.hit("new", limit=5, window=timedelta(minutes=15), now=now)

    forget_old_windows(db_session, now=now)

    keys = db_session.execute(text("SELECT key FROM rate_limits")).scalars().all()
    assert keys == ["new"]
