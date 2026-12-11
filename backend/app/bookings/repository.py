"""All SQL for bookings."""

from typing import Protocol

from sqlalchemy.orm import Session

from app.bookings.models import Booking


class BookingStore(Protocol):
    def add(self, booking: Booking) -> Booking: ...


class BookingRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, booking: Booking) -> Booking:
        self.session.add(booking)
        self.session.flush()
        self.session.refresh(booking)
        return booking
