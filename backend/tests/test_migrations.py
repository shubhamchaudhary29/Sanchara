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
