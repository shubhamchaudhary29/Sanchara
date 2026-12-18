"""Smaller fixes from the repository review (TB-91)."""

import re
import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth.models import User
from app.bookings.repository import BookingRepository
from app.bookings.service import BookingService
from app.core.errors import ConflictError
from app.events.models import Event
from app.events.repository import EventRepository
from tests.conftest import TEST_DATABASE_URL


def test_reusing_an_idempotency_key_for_a_different_booking_is_refused(
    client: TestClient, make_user, make_event
) -> None:
    _, headers = make_user()
    first, second = make_event(code="A-1", seats=10), make_event(code="B-1", seats=10)
    key = {"Idempotency-Key": "pay-once-123"}

    original = client.post(
        f"/api/events/{first.id}/book", json={"tickets": 2}, headers={**headers, **key}
    )
    replay = client.post(
        f"/api/events/{first.id}/book", json={"tickets": 2}, headers={**headers, **key}
    )
    other_count = client.post(
        f"/api/events/{first.id}/book", json={"tickets": 3}, headers={**headers, **key}
    )
    other_event = client.post(
        f"/api/events/{second.id}/book", json={"tickets": 2}, headers={**headers, **key}
    )

    assert original.status_code == 201
    assert replay.json()["id"] == original.json()["id"]  # a true repeat still returns it
    for response in (other_count, other_event):
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


@pytest.mark.parametrize("bad", ["has spaces", "x" * 65, "line\tbreak", "<script>"])
def test_a_bad_request_id_is_replaced(client: TestClient, bad: str) -> None:
    response = client.get("/api/health", headers={"X-Request-ID": bad})

    echoed = response.headers["X-Request-ID"]
    assert echoed != bad
    assert re.fullmatch(r"[A-Za-z0-9._-]{1,64}", echoed)


def test_a_good_request_id_is_kept(client: TestClient) -> None:
    response = client.get("/api/health", headers={"X-Request-ID": "trace-abc.123_x"})

    assert response.headers["X-Request-ID"] == "trace-abc.123_x"


def test_two_people_picking_the_same_seats_at_once_one_wins(committed_db) -> None:
    engine = create_engine(TEST_DATABASE_URL, pool_size=4, max_overflow=0)
    factory = sessionmaker(bind=engine)
    with factory() as s:
        asha = User(name="Asha", email="asha@example.com", password_hash="x")
        ravi = User(name="Ravi", email="ravi@example.com", password_hash="x")
        show = Event(
            code="SAME-SEATS",
            name="Interstellar",
            venue="PVR Saket",
            category="movie",
            starts_at=datetime.now(UTC) + timedelta(days=1),
            ticket_price=Decimal("300.00"),
            seats_available=24,
            seat_capacity=24,
        )
        s.add_all([asha, ravi, show])
        s.commit()
        people, show_id = [asha.id, ravi.id], show.id

    start = threading.Barrier(2)
    outcomes: list[str] = []
    lock = threading.Lock()

    def pick(user_id) -> None:
        with factory() as s:
            service = BookingService(EventRepository(s), BookingRepository(s))
            start.wait()
            try:
                service.book(user_id=user_id, event_id=show_id, tickets=2, seats=["A5", "A6"])
                s.commit()
                outcome = "booked"
            except ConflictError as exc:
                s.rollback()
                outcome = exc.code
        with lock:
            outcomes.append(outcome)

    threads = [threading.Thread(target=pick, args=(p,)) for p in people]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    engine.dispose()

    assert sorted(outcomes) == ["SEAT_TAKEN", "booked"]
