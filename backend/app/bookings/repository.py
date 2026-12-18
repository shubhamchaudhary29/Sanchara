"""All SQL for bookings."""

import uuid
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Literal, Protocol

from sqlalchemy import and_, delete, exists, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.bookings.models import Booking, BookingSeat, BookingStatus
from app.events.models import Event


class DuplicateIdempotencyKey(Exception):
    """Another request already created a booking with this user's key."""


class SeatTaken(Exception):
    """Someone already holds one of the seats asked for."""

    def __init__(self, taken: list[str]) -> None:
        super().__init__(", ".join(taken))
        self.taken = taken


class DuplicatePendingHold(Exception):
    """This user already holds an unpaid booking for this event."""


When = Literal["upcoming", "past"]


class BookingStore(Protocol):
    def add(self, booking: Booking) -> Booking: ...
    def get_by_key(self, user_id: uuid.UUID, key: str) -> Booking | None: ...
    def pending_for(self, user_id: uuid.UUID, event_id: uuid.UUID) -> Booking | None: ...
    def lock_user(self, user_id: uuid.UUID) -> None: ...
    def live_holds(self, user_id: uuid.UUID, now: datetime) -> int: ...
    def savepoint(self) -> AbstractContextManager: ...
    def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        limit: int,
        offset: int,
        when: When | None = None,
        now: datetime | None = None,
    ) -> tuple[list[Booking], int]: ...
    def get(self, booking_id: uuid.UUID) -> Booking | None: ...
    def cancel_if_allowed(
        self, booking_id: uuid.UUID, user_id: uuid.UUID, *, now: datetime
    ) -> tuple[int, uuid.UUID] | None: ...
    def release_seats(self, booking_id: uuid.UUID, event_id: uuid.UUID, seats: int) -> None: ...
    def expire_hold(self, booking_id: uuid.UUID) -> bool: ...
    def expire_holds(
        self, *, now: datetime, event_id: uuid.UUID | None = None, batch: int = 100
    ) -> int: ...
    def attach_order(self, booking_id: uuid.UUID, order_id: str) -> None: ...
    def taken_seats(self, event_id: uuid.UUID) -> set[str]: ...
    def hold_seats(self, booking: Booking, labels: list[str]) -> None: ...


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
            if "uq_bookings_one_pending_per_user_event" in str(exc.orig):
                raise DuplicatePendingHold from exc
            raise
        self.session.refresh(booking)
        return booking

    def get_by_key(self, user_id: uuid.UUID, key: str) -> Booking | None:
        return self.session.scalar(
            select(Booking).where(Booking.user_id == user_id, Booking.idempotency_key == key)
        )

    def lock_user(self, user_id: uuid.UUID) -> None:
        """Until commit, one booking request at a time for this user."""
        self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
            {"k": f"holds:{user_id}"},
        )

    def live_holds(self, user_id: uuid.UUID, now: datetime) -> int:
        return self.session.scalar(
            select(func.count())
            .select_from(Booking)
            .where(
                Booking.user_id == user_id,
                Booking.status == "pending_payment",
                Booking.expires_at > now,
            )
        )

    def pending_for(self, user_id: uuid.UUID, event_id: uuid.UUID) -> Booking | None:
        return self.session.scalar(
            select(Booking).where(
                Booking.user_id == user_id,
                Booking.event_id == event_id,
                Booking.status == "pending_payment",
            )
        )

    def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        limit: int,
        offset: int,
        when: When | None = None,
        now: datetime | None = None,
    ) -> tuple[list[Booking], int]:
        mine = [Booking.user_id == user_id]
        if when is not None:
            # Upcoming: still live (held or confirmed) and the event hasn't started. Past: the rest.
            live = and_(
                Booking.status.in_(("pending_payment", "confirmed")),
                Booking.event_id == Event.id,
                Event.starts_at > now,
            )
            upcoming = exists().where(Event.id == Booking.event_id).where(live)
            mine.append(upcoming if when == "upcoming" else ~upcoming)
        total = self.session.scalar(select(func.count()).select_from(Booking).where(*mine))
        # One joined query for bookings and their events: no N+1.
        rows = self.session.scalars(
            select(Booking)
            .options(joinedload(Booking.event))
            .where(*mine)
            .order_by(Booking.booked_at.desc(), Booking.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return list(rows), total or 0

    def get(self, booking_id: uuid.UUID) -> Booking | None:
        return self.session.scalar(
            select(Booking).options(joinedload(Booking.event)).where(Booking.id == booking_id)
        )

    def cancel_if_allowed(
        self, booking_id: uuid.UUID, user_id: uuid.UUID, *, now: datetime
    ) -> tuple[int, uuid.UUID] | None:
        """Cancel in ONE statement, only if every rule holds. Returns (tickets, event_id) or None.

        The status check is part of the UPDATE, so of two simultaneous cancels only the first
        matches the row; the second re-checks after the row lock and finds it already cancelled.
        """
        row = self.session.execute(
            update(Booking)
            .where(
                Booking.id == booking_id,
                Booking.user_id == user_id,
                Booking.status == BookingStatus.CONFIRMED,
                Booking.event_id == Event.id,
                Event.starts_at > now,
            )
            .values(status=BookingStatus.CANCELLED, cancelled_at=now)
            .returning(Booking.tickets, Booking.event_id)
            .execution_options(synchronize_session=False)
        ).first()
        return (row.tickets, row.event_id) if row else None

    def release_seats(self, booking_id: uuid.UUID, event_id: uuid.UUID, seats: int) -> None:
        """Free a booking's seats: delete its seat rows and put the count back, in the caller's
        transaction, right after the guarded status change that makes this happen only once."""
        self.session.execute(delete(BookingSeat).where(BookingSeat.booking_id == booking_id))
        self.session.execute(
            update(Event)
            .where(Event.id == event_id)
            .values(seats_available=Event.seats_available + seats)
            .execution_options(synchronize_session=False)
        )
        self.session.expire_all()

    def expire_hold(self, booking_id: uuid.UUID) -> bool:
        """Give up an unpaid hold now: mark it expired and return its seats, exactly once."""
        row = self.session.execute(
            update(Booking)
            .where(Booking.id == booking_id, Booking.status == "pending_payment")
            .values(status="expired")
            .returning(Booking.tickets, Booking.event_id)
            .execution_options(synchronize_session=False)
        ).first()
        if row is None:
            return False
        self.release_seats(booking_id, row.event_id, row.tickets)
        return True

    def attach_order(self, booking_id: uuid.UUID, order_id: str) -> None:
        """Store the order id once; a booking never switches to another order."""
        self.session.execute(
            update(Booking)
            .where(Booking.id == booking_id, Booking.provider_order_id.is_(None))
            .values(provider_order_id=order_id)
            .execution_options(synchronize_session=False)
        )
        self.session.expire_all()

    def expire_holds(
        self, *, now: datetime, event_id: uuid.UUID | None = None, batch: int = 100
    ) -> int:
        """Expire up to `batch` unpaid holds past their time and return their seats, in ONE
        statement. Rows another transaction has locked (a payment being confirmed right now)
        are skipped, never waited for, so two sweepers can't release the same seats twice.
        Returns how many holds expired.
        """
        expired = self.session.scalar(
            text(
                """
                WITH due AS (
                    SELECT id FROM bookings
                    WHERE status = 'pending_payment' AND expires_at < :now
                      AND (CAST(:event_id AS uuid) IS NULL OR event_id = CAST(:event_id AS uuid))
                    ORDER BY id
                    FOR UPDATE SKIP LOCKED
                    LIMIT :batch
                ),
                expired AS (
                    UPDATE bookings SET status = 'expired'
                    WHERE id IN (SELECT id FROM due)
                    RETURNING id, event_id, tickets
                ),
                freed AS (
                    DELETE FROM booking_seats WHERE booking_id IN (SELECT id FROM expired)
                ),
                released AS (
                    UPDATE events SET seats_available = events.seats_available + freed.seats
                    FROM (SELECT event_id, sum(tickets) AS seats FROM expired GROUP BY event_id)
                        AS freed
                    WHERE events.id = freed.event_id
                    RETURNING events.id
                )
                SELECT count(*) FROM expired
                """
            ),
            {"now": now, "event_id": event_id, "batch": batch},
        )
        self.session.expire_all()
        return expired or 0

    def taken_seats(self, event_id: uuid.UUID) -> set[str]:
        """Seats held or sold right now. Call with the event row locked (after reserve_seats)."""
        return set(
            self.session.scalars(
                select(BookingSeat.seat_label)
                .join(Booking, Booking.id == BookingSeat.booking_id)
                .where(
                    BookingSeat.event_id == event_id,
                    Booking.status.in_(("pending_payment", "confirmed")),
                )
            )
        )

    def hold_seats(self, booking: Booking, labels: list[str]) -> None:
        """Give the booking these seats. Rows left by bookings that are no longer live are
        cleared first (the event row is locked, so nobody else is choosing seats here)."""
        taken = sorted(set(labels) & self.taken_seats(booking.event_id), key=labels.index)
        if taken:
            raise SeatTaken(taken)
        self.session.add_all(
            BookingSeat(event_id=booking.event_id, seat_label=s, booking_id=booking.id)
            for s in labels
        )
        booking.seat_labels = labels
        try:
            self.session.flush()
        except IntegrityError as exc:  # the primary key is the last word on who holds a seat
            raise SeatTaken(list(labels)) from exc
