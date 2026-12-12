"""Fill an empty database with demo data. Usage: python -m app.seed_demo

Creates an admin (admin@sanchara.dev / admin12345), a user (asha@sanchara.dev / asha12345),
upcoming movies, trains, buses and flights, and a few bookings. Does nothing if events
already exist.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.auth.repository import UserRepository
from app.bookings.repository import BookingRepository
from app.bookings.service import BookingService
from app.core.db import get_engine
from app.core.security import hash_password
from app.events.models import Event
from app.events.repository import EventRepository
from app.seed_admin import seed_admin

# code, name, venue, category, days ahead, departure hour (IST), price, seats, route
# route is (origin, destination, hours long, operator) for transport and None for movies.
EVENTS = [
    ("MOV-PVR-27", "Dhurandhar", "PVR Select Citywalk, Delhi", "movie", 2, 19, 350, 120, None),
    ("MOV-INX-27", "Ikkis", "INOX Nariman Point, Mumbai", "movie", 4, 21, 280, 6, None),
    (
        "TRN-12951-27",
        "12951 Mumbai Rajdhani",
        "New Delhi (NDLS)",
        "train",
        6,
        17,
        3200,
        400,
        ("New Delhi", "Mumbai Central", 16, "Indian Railways"),
    ),
    (
        "TRN-12002-27",
        "12002 Bhopal Shatabdi",
        "New Delhi (NDLS)",
        "train",
        3,
        6,
        1400,
        0,
        ("New Delhi", "Bhopal", 8, "Indian Railways"),
    ),
    (
        "BUS-DLJP-27",
        "Delhi to Jaipur Volvo",
        "Kashmere Gate ISBT, Delhi",
        "bus",
        5,
        23,
        899,
        40,
        ("Delhi", "Jaipur", 6, "RSRTC"),
    ),
    (
        "FLT-6E2134-27",
        "6E 2134 Delhi to Bengaluru",
        "Indira Gandhi International (DEL)",
        "flight",
        9,
        8,
        5600,
        9,
        ("Delhi", "Bengaluru", 3, "IndiGo"),
    ),
]


def seed(session: Session) -> None:
    if session.scalar(select(func.count()).select_from(Event)):
        print("Events already exist; nothing to do.")
        return
    seed_admin(session, email="admin@sanchara.dev", password="admin12345", name="Admin")
    users = UserRepository(session)
    asha = users.create(
        name="Asha Verma", email="asha@sanchara.dev", password_hash=hash_password("asha12345")
    )
    now = datetime.now(UTC).replace(minute=30, second=0, microsecond=0)
    for code, name, venue, category, days, hour, price, seats, route in EVENTS:
        # IST is UTC+5:30, so h:00 IST is (h-6):30 UTC; `now` is already at minute 30.
        starts = (now + timedelta(days=days)).replace(hour=(hour - 6) % 24)
        origin, destination, hours, operator = route or (None, None, None, None)
        session.add(
            Event(
                code=code,
                name=name,
                venue=venue,
                category=category,
                starts_at=starts,
                ticket_price=Decimal(price),
                seats_available=seats,
                origin=origin,
                destination=destination,
                arrives_at=starts + timedelta(hours=hours) if route else None,
                operator=operator,
            )
        )
    session.flush()
    bookings = BookingService(EventRepository(session), BookingRepository(session))
    by_code = {e.code: e for e in session.scalars(select(Event))}
    bookings.book(user_id=asha.id, event_id=by_code["TRN-12951-27"].id, tickets=2)
    bookings.book(user_id=asha.id, event_id=by_code["MOV-PVR-27"].id, tickets=3)
    cancelled, _ = bookings.book(user_id=asha.id, event_id=by_code["BUS-DLJP-27"].id, tickets=1)
    bookings.cancel(booking_id=cancelled.id, user_id=asha.id)
    print("Demo data ready: admin@sanchara.dev / admin12345, asha@sanchara.dev / asha12345")


def main() -> None:
    with sessionmaker(bind=get_engine())() as session:
        seed(session)
        session.commit()


if __name__ == "__main__":
    main()
