"""Housekeeping for payments. Usage: python -m app.payments.sweep (or make sweep)

Expires unpaid holds whose 10 minutes are up and puts their seats back on sale.
Safe to run as often as you like, and from several places at once.
"""

from datetime import UTC, datetime

from sqlalchemy.orm import sessionmaker

from app.bookings.repository import BookingRepository
from app.core.db import get_engine


def expire_all_due_holds(session, now: datetime) -> int:
    total = 0
    while expired := BookingRepository(session).expire_holds(now=now):
        session.commit()
        total += expired
    return total


def main() -> None:
    with sessionmaker(bind=get_engine())() as session:
        expired = expire_all_due_holds(session, datetime.now(UTC))
    print(f"Expired {expired} unpaid holds and returned their seats.")


if __name__ == "__main__":
    main()
