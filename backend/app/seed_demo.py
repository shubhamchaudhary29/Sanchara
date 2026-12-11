"""Fill an empty database with demo data. Usage: python -m app.seed_demo

Creates an admin (admin@sanchara.dev / admin12345), a user (asha@sanchara.dev / asha12345),
a spread of upcoming events and a few bookings. Does nothing if events already exist.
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

EVENTS = [
    ("CP-DEL-27", "Coldplay: Music of the Spheres", "JLN Stadium, Delhi", "concert", 9, 4500, 1200),
    ("ARJ-MUM-27", "Arijit Singh Live", "NSCI Dome, Mumbai", "concert", 15, 2999, 6),
    (
        "PYC-BLR-27",
        "PyCon India",
        "NIMHANS Convention Centre, Bengaluru",
        "conference",
        21,
        1500,
        350,
    ),
    ("IPL-FIN-27", "IPL Final", "Narendra Modi Stadium, Ahmedabad", "sports", 30, 3500, 0),
    (
        "MUG-DEL-27",
        "Mughal-e-Azam: The Musical",
        "Kamani Auditorium, Delhi",
        "theatre",
        12,
        1800,
        85,
    ),
    (
        "ISL-KOC-27",
        "ISL: Kerala Blasters vs Bengaluru FC",
        "JLN Stadium, Kochi",
        "sports",
        6,
        650,
        2400,
    ),
    ("DSUM-HYD-27", "DevSummit Hyderabad", "HICC, Hyderabad", "conference", 40, 999, 500),
    (
        "ZKR-PUN-27",
        "Zakir Khan: Papa Yaar",
        "Balgandharva Rangmandir, Pune",
        "theatre",
        18,
        1200,
        9,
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
    for code, name, venue, category, days, price, seats in EVENTS:
        session.add(
            Event(
                code=code,
                name=name,
                venue=venue,
                category=category,
                starts_at=(now + timedelta(days=days)).replace(hour=13),
                ticket_price=Decimal(price),
                seats_available=seats,
            )
        )
    session.flush()
    bookings = BookingService(EventRepository(session), BookingRepository(session))
    by_code = {e.code: e for e in session.scalars(select(Event))}
    bookings.book(user_id=asha.id, event_id=by_code["CP-DEL-27"].id, tickets=2)
    bookings.book(user_id=asha.id, event_id=by_code["PYC-BLR-27"].id, tickets=1)
    cancelled, _ = bookings.book(user_id=asha.id, event_id=by_code["MUG-DEL-27"].id, tickets=3)
    bookings.cancel(booking_id=cancelled.id, user_id=asha.id)
    print("Demo data ready: admin@sanchara.dev / admin12345, asha@sanchara.dev / asha12345")


def main() -> None:
    with sessionmaker(bind=get_engine())() as session:
        seed(session)
        session.commit()


if __name__ == "__main__":
    main()
