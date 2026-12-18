"""The ticket email task must see the booking it's about.

Found in the TB-81 live run: a booked flight sent no email. Background tasks ran before the
request's session committed (get_db commits when the dependency exits), so the task's own
session couldn't see the new booking yet and quietly did nothing. Unit tests override get_db
with a rollback session, so only a test with real commits shows it.
"""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth.models import User
from app.bookings.confirmation import get_confirmation_sender
from app.core.db import get_db
from app.core.tokens import create_access_token
from app.events.models import Event
from app.main import create_app


def test_the_ticket_email_task_sees_the_committed_booking(committed_db) -> None:
    with committed_db() as s:
        user = User(name="Asha", email="asha@example.com", password_hash="x")
        event = Event(
            code="QP-1128",
            name="QP 1128",
            venue="Delhi (DEL)",
            category="flight",
            origin="Delhi",
            destination="Goa",
            starts_at=datetime.now(UTC) + timedelta(days=1),
            arrives_at=datetime.now(UTC) + timedelta(days=1, hours=2),
            ticket_price=Decimal("4980.00"),
            seats_available=10,
            seat_capacity=10,
        )
        s.add_all([user, event])
        s.commit()
        user_id, event_id = user.id, event.id

    def real_get_db() -> Iterator:
        """Same shape as app.core.db.get_db: commit on the way out."""
        session = committed_db()
        try:
            yield session
            session.commit()
        finally:
            session.close()

    seen: list[str | None] = []

    def task(booking_id) -> None:
        with committed_db() as s:  # a fresh session, like the real task
            seen.append(
                s.execute(
                    text("SELECT status FROM bookings WHERE id = :id"), {"id": booking_id}
                ).scalar()
            )

    app = create_app()
    app.dependency_overrides[get_db] = real_get_db
    app.dependency_overrides[get_confirmation_sender] = lambda: task
    with TestClient(app) as client:
        response = client.post(
            f"/api/events/{event_id}/book",
            json={"tickets": 1},
            headers={"Authorization": f"Bearer {create_access_token(user_id, 'user')}"},
        )

    assert response.status_code == 201
    assert seen == ["confirmed"]
