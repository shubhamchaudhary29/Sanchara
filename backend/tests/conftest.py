"""Shared test fixtures.

Tests run against a real PostgreSQL database (TEST_DATABASE_URL), never SQLite,
because locking and constraint behaviour are part of what we test.
"""

import os
from collections.abc import Iterator
from pathlib import Path

TEST_DATABASE_URL = os.environ.setdefault(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/sanchara_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production-32chars+")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from app.core.db import get_db  # noqa: E402
from app.main import create_app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Migrate the test database to the latest schema once per test run."""
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    alembic_cfg.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(alembic_cfg, "head")

    test_engine = create_engine(TEST_DATABASE_URL)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    """A session whose changes are rolled back after each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def committed_db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    """Real commits, for concurrency tests. Every table is emptied afterwards."""
    factory = sessionmaker(bind=engine)
    yield factory
    with engine.begin() as conn:
        tables = (
            conn.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
                )
            )
            .scalars()
            .all()
        )
        if tables:
            conn.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))


def _no_ticket_emails(app) -> None:
    """Ticket emails have their own tests; elsewhere the background task does nothing."""
    from app.bookings.confirmation import get_confirmation_sender

    app.dependency_overrides[get_confirmation_sender] = lambda: lambda booking_id: None


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """An API client whose requests share the test's rolled-back session."""
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    _no_ticket_emails(app)
    with TestClient(app) as test_client:
        yield test_client


def _create_user(db_session: Session, role: str) -> tuple[object, dict[str, str]]:
    import uuid

    from app.auth.repository import UserRepository
    from app.core.tokens import create_access_token

    user = UserRepository(db_session).create(
        name=f"{role.title()} User",
        email=f"{role}-{uuid.uuid4().hex[:8]}@example.com",
        password_hash="not-used-in-these-tests",
        role=role,
    )
    return user, {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}


@pytest.fixture
def make_user(db_session: Session):
    """make_user(role="user") -> (user, auth headers)."""
    return lambda role="user": _create_user(db_session, role)


@pytest.fixture
def admin_headers(make_user) -> dict[str, str]:
    return make_user("admin")[1]


@pytest.fixture
def user_headers(make_user) -> dict[str, str]:
    return make_user("user")[1]


TRANSPORT = ("train", "bus", "flight")


def route_payload(category: str = "train", **overrides) -> dict:
    """A valid create body for a train, bus or flight: departure in a week, five hours long."""
    from datetime import UTC, datetime, timedelta

    departs = datetime.now(UTC) + timedelta(days=7)
    body = event_payload(
        code=f"{category.upper()}-12951",
        name="Mumbai Rajdhani",
        venue="New Delhi (NDLS)",
        category=category,
        starts_at=departs.isoformat(),
        origin="New Delhi",
        destination="Mumbai Central",
        arrives_at=(departs + timedelta(hours=16)).isoformat(),
        operator="Indian Railways",
    )
    body.update(overrides)
    return body


def event_payload(**overrides) -> dict:
    """A valid create-event body, one week from now."""
    from datetime import UTC, datetime, timedelta

    body = {
        "code": "CP-DEL-2026",
        "name": "Coldplay Live",
        "venue": "JLN Stadium, Delhi",
        "category": "movie",
        "starts_at": (datetime.now(UTC) + timedelta(days=7)).isoformat(),
        "ticket_price": "2500.00",
        "seats_available": 500,
    }
    body.update(overrides)
    return body


@pytest.fixture
def make_event(db_session: Session):
    """make_event(days=7, seats=100, **fields) -> Event, inserted directly (bypasses API rules)."""
    import uuid
    from datetime import UTC, datetime, timedelta
    from decimal import Decimal

    from app.events.models import Event

    def _make(days: float = 7, seats: int = 100, **fields):
        values = {
            "code": f"EV-{uuid.uuid4().hex[:8]}",
            "name": "Test Event",
            "venue": "Test Hall",
            "category": "movie",
            "starts_at": datetime.now(UTC) + timedelta(days=days),
            "ticket_price": Decimal("500.00"),
            "seats_available": seats,
        }
        values.update(fields)
        if values["category"] in TRANSPORT and "origin" not in fields:
            # Transport rows need a route; give them a plausible one unless the test sets its own.
            values["origin"] = "New Delhi"
            values["destination"] = "Jaipur"
            values["arrives_at"] = values["starts_at"] + timedelta(hours=5)
        event = Event(**values)
        db_session.add(event)
        db_session.flush()
        return event

    return _make


@pytest.fixture
def gateway():
    """An in-memory Razorpay."""
    from tests.payments.fake_gateway import FakeGateway

    return FakeGateway()


@pytest.fixture
def pay_client(db_session: Session, gateway) -> Iterator[TestClient]:
    """An API client with payments on, talking to the fake gateway."""
    from app.payments.dependencies import get_gateway

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_gateway] = lambda: gateway
    _no_ticket_emails(app)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_vendor(db_session: Session, make_user):
    """make_vendor(status="verified", categories=["bus"]) -> (vendor, auth headers)."""

    def _make(status: str = "verified", categories: list[str] | None = None, name="Shree Travels"):
        user, headers = make_user()
        from app.vendors.models import Vendor

        vendor = Vendor(
            user_id=user.id,
            business_name=name,
            contact_phone="9810012345",
            categories=categories or ["bus", "train"],
            status=status,
            status_reason="Earlier reason" if status in ("rejected", "suspended") else None,
        )
        db_session.add(vendor)
        db_session.flush()
        return vendor, headers

    return _make
