"""All SQL for bookings."""

import uuid
from contextlib import AbstractContextManager
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.bookings.models import Booking


class DuplicateIdempotencyKey(Exception):
    """Another request already created a booking with this user's key."""


class BookingStore(Protocol):
    def add(self, booking: Booking) -> Booking: ...
    def get_by_key(self, user_id: uuid.UUID, key: str) -> Booking | None: ...
    def savepoint(self) -> AbstractContextManager: ...
    def list_for_user(
        self, user_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[Booking], int]: ...


class BookingRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def savepoint(self) -> AbstractContextManager:
        """Everything inside is undone together if it fails (seat reservation included)."""
        return self.session.begin_nested()

    def add(self, booking: Booking) -> Booking:
        self.session.add(booking)
        try:
            self.session.flush()
        except IntegrityError as exc:
            if "uq_bookings_user_idempotency_key" in str(exc.orig):
                raise DuplicateIdempotencyKey from exc
            raise
        self.session.refresh(booking)
        return booking

    def get_by_key(self, user_id: uuid.UUID, key: str) -> Booking | None:
        return self.session.scalar(
            select(Booking).where(Booking.user_id == user_id, Booking.idempotency_key == key)
        )

    def list_for_user(
        self, user_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[Booking], int]:
        total = self.session.scalar(
            select(func.count()).select_from(Booking).where(Booking.user_id == user_id)
        )
        # One joined query for bookings and their events: no N+1.
        rows = self.session.scalars(
            select(Booking)
            .options(joinedload(Booking.event))
            .where(Booking.user_id == user_id)
            .order_by(Booking.booked_at.desc(), Booking.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return list(rows), total or 0
