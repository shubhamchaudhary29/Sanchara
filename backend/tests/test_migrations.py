"""Migrations that change existing data are tested against a scratch database of their own."""

import uuid
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from tests.conftest import BACKEND_DIR, TEST_DATABASE_URL


@pytest.fixture
def scratch_db() -> Iterator[tuple[Config, str]]:
    """An empty database, dropped afterwards. Yields (alembic config, url)."""
    name = f"sanchara_mig_{uuid.uuid4().hex[:8]}"
    admin = create_engine(TEST_DATABASE_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    url = make_url(TEST_DATABASE_URL).set(database=name).render_as_string(hide_password=False)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    try:
        yield cfg, url
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def test_migrations_apply_roll_back_and_apply_again(scratch_db) -> None:
    cfg, _ = scratch_db

    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def test_categories_migration_refuses_to_relabel_v1_events(scratch_db) -> None:
    cfg, url = scratch_db
    command.upgrade(cfg, "0003")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO events (id, code, name, venue, category, starts_at, ticket_price, "
                "seats_available) VALUES (gen_random_uuid(), 'CP', 'Coldplay', 'JLN', 'concert', "
                "now() + interval '7 days', 100, 10)"
            )
        )
    engine.dispose()

    with pytest.raises(Exception, match="reseed"):
        command.upgrade(cfg, "head")


def test_seats_migration_backfills_capacity_and_labels_for_live_bookings(scratch_db) -> None:
    cfg, url = scratch_db
    command.upgrade(cfg, "0008")
    engine = create_engine(url)
    with engine.begin() as conn:
        user = conn.scalar(
            text(
                "INSERT INTO users (id, name, email, password_hash) "
                "VALUES (gen_random_uuid(), 'A', 'a@x.com', 'x') RETURNING id"
            )
        )
        event = conn.scalar(
            text(
                "INSERT INTO events (id, code, name, venue, category, starts_at, ticket_price, "
                "seats_available) VALUES (gen_random_uuid(), 'M1', 'Show', 'Hall', 'movie', "
                "now() + interval '7 days', 100, 8) RETURNING id"
            )
        )
        for tickets, status in ((2, "confirmed"), (1, "pending_payment"), (5, "cancelled")):
            conn.execute(
                text(
                    "INSERT INTO bookings (id, user_id, event_id, tickets, unit_price, "
                    "total_price, status) VALUES (gen_random_uuid(), :u, :e, :t, 100, 100 * :t, :s)"
                ),
                {"u": user, "e": event, "t": tickets, "s": status},
            )

    command.upgrade(cfg, "head")

    with engine.begin() as conn:
        capacity = conn.scalar(text("SELECT seat_capacity FROM events"))
        seats = sorted(conn.scalars(text("SELECT seat_label FROM booking_seats")))
        cancelled = conn.scalar(text("SELECT seat_labels FROM bookings WHERE status = 'cancelled'"))
    engine.dispose()
    assert capacity == 11
    assert seats == ["A1", "A2", "A3"]
    assert cancelled is None


def test_canonical_email_migration_keeps_the_oldest_account_per_inbox(scratch_db) -> None:
    """Accounts that already share a Gmail inbox keep working; only the oldest gets the
    canonical form, so the new unique constraint can be added."""
    cfg, url = scratch_db
    command.upgrade(cfg, "0016")
    engine = create_engine(url)
    with engine.begin() as conn:
        for email, minutes_ago in [
            ("asha@gmail.com", 10),
            ("A.Sha+x@googlemail.com", 5),
            ("Ravi@Example.com", 1),
        ]:
            conn.execute(
                text(
                    "INSERT INTO users (id, name, email, password_hash, role, created_at) "
                    "VALUES (gen_random_uuid(), 'X', :e, 'x', 'user', "
                    "now() - make_interval(mins => :m))"
                ),
                {"e": email, "m": minutes_ago},
            )

    command.upgrade(cfg, "head")

    with engine.begin() as conn:
        rows = dict(conn.execute(text("SELECT email, email_canonical FROM users")).all())
    engine.dispose()
    assert rows == {
        "asha@gmail.com": "asha@gmail.com",
        "A.Sha+x@googlemail.com": None,
        "Ravi@Example.com": "ravi@example.com",
    }
