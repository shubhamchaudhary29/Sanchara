"""Business rules for bookings. No FastAPI or SQL in here."""

import uuid
from collections.abc import Callable
from datetime import datetime

from app.bookings.models import Booking, BookingStatus
from app.bookings.repository import (
    BookingStore,
    DuplicateIdempotencyKey,
    DuplicatePendingHold,
    SeatTaken,
    When,
)
from app.core.errors import ConflictError, DomainValidationError, NotFoundError
from app.core.paging import cap_page_size, utc_now
from app.events.repository import EventStore
from app.events.seating import SCHEMES, labels, lowest_free, positions
from app.payments.money import to_paise

MAX_HOLDS = 3


class BookingService:
    def __init__(
        self,
        events: EventStore,
        bookings: BookingStore,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self.events = events
        self.bookings = bookings
        self.now = now

    def book(
        self,
        *,
        user_id: uuid.UUID,
        event_id: uuid.UUID,
        tickets: int,
        idempotency_key: str | None = None,
        hold_until: datetime | None = None,
        seats: list[str] | None = None,
    ) -> tuple[Booking, bool]:
        """Book tickets. Returns (booking, created); created is False for an idempotent repeat.

        With hold_until, a paid booking is only a hold (pending_payment) until then; free
        listings, and every booking when hold_until is None, are confirmed at once.
        """
        if idempotency_key:
            # One request at a time per user, then look for the key: a parallel replay waits
            # for the first request to commit and gets its booking, instead of tripping the
            # hold limits.
            self.bookings.lock_user(user_id)
            existing = self.bookings.get_by_key(user_id, idempotency_key)
            if existing is not None:
                if not _same_request(existing, event_id, tickets, seats):
                    raise DomainValidationError(
                        "This Idempotency-Key was already used for a different booking. "
                        "Use a new key for a new booking.",
                        code="IDEMPOTENCY_KEY_REUSED",
                    )
                return existing, False
        now = self.now()
        # Expired holds on this event go back on sale first, so they never turn a buyer away,
        # including the buyer whose own hold just ran out.
        self.bookings.expire_holds(now=now, event_id=event_id)
        self._refuse_second_hold(user_id, event_id)
        if hold_until is not None:
            self._refuse_too_many_holds(user_id, now)
        try:
            with self.bookings.savepoint():
                price = self.events.reserve_seats(event_id, tickets, now=now)
                if price is None:
                    raise self._why_refused(event_id, tickets, now)
                needs_payment = hold_until is not None and price * tickets > 0
                booking = self.bookings.add(
                    Booking(
                        user_id=user_id,
                        event_id=event_id,
                        tickets=tickets,
                        unit_price=price,
                        total_price=price * tickets,
                        amount_paise=to_paise(price * tickets),
                        status=(
                            BookingStatus.PENDING_PAYMENT
                            if needs_payment
                            else BookingStatus.CONFIRMED
                        ),
                        expires_at=hold_until if needs_payment else None,
                        idempotency_key=idempotency_key,
                    )
                )
                self._assign_seats(booking, seats)
        except SeatTaken as exc:
            raise ConflictError(
                "Sorry, someone just took " + ", ".join(exc.taken) + ". Pick other seats.",
                code="SEAT_TAKEN",
                details={"taken": exc.taken},
            ) from exc
        except DuplicatePendingHold:
            # A parallel request from the same user won the hold; our seats were rolled back.
            self._refuse_second_hold(user_id, event_id)
            raise
        except DuplicateIdempotencyKey:
            # A parallel request with the same key won. The savepoint rolled back our seat
            # reservation, so return the winner's booking instead.
            return self.bookings.get_by_key(user_id, idempotency_key), False
        return booking, True

    def _assign_seats(self, booking: Booking, chosen: list[str] | None) -> None:
        """The seats picked, or the lowest free ones (the event row is locked here)."""
        event = self.events.get_active(booking.event_id)
        if chosen is not None:
            self._require_pickable(event, chosen)
            self.bookings.hold_seats(booking, chosen)
            return
        seats = lowest_free(
            event.category,
            event.seat_capacity,
            taken=self.bookings.taken_seats(booking.event_id),
            count=booking.tickets,
        )
        if seats is None:  # counts and seat rows disagree: refuse rather than oversell
            raise ConflictError("Not enough seats left.", code="NOT_ENOUGH_SEATS")
        self.bookings.hold_seats(booking, seats)

    @staticmethod
    def _require_pickable(event, chosen: list[str]) -> None:
        if not SCHEMES[event.category].customer_picks:
            raise DomainValidationError(
                f"Seats on a {event.category} are assigned for you; just say how many.",
                code="INVALID_SEAT",
            )
        layout = set(labels(event.category, event.seat_capacity))
        unknown = [s for s in chosen if s not in layout]
        if unknown:
            raise DomainValidationError(
                "These seats don't exist here: " + ", ".join(unknown) + ".",
                code="INVALID_SEAT",
                details=[{"field": "seats", "message": ", ".join(unknown)}],
            )

    def seat_map(self, event_id: uuid.UUID) -> dict:
        """The layout of a listing anyone can book, with taken seats marked (holds count)."""
        event = self.events.get_listed(event_id)
        if event is None:
            raise NotFoundError("Event not found.")
        scheme = SCHEMES[event.category]
        taken = self.bookings.taken_seats(event_id)
        seats = positions(event.category, event.seat_capacity)
        return {
            "scheme": event.category,
            "rows": (seats[-1][0] + 1) if seats else 0,
            "columns": scheme.columns,
            "aisles_after": list(scheme.aisles_after),
            "picks": "customer" if scheme.customer_picks else "server",
            "seats": [
                {"label": label, "row": row, "col": col, "taken": label in taken}
                for row, col, label in seats
            ],
        }

    def _refuse_too_many_holds(self, user_id: uuid.UUID, now: datetime) -> None:
        """At most MAX_HOLDS unpaid bookings at once, across all shows, so nobody can sit on
        seats everywhere. A per-user lock makes parallel requests count one at a time."""
        self.bookings.lock_user(user_id)
        if self.bookings.live_holds(user_id, now) >= MAX_HOLDS:
            raise ConflictError(
                f"You already have {MAX_HOLDS} bookings waiting for payment. "
                "Pay for one or let it lapse first.",
                code="TOO_MANY_HOLDS",
            )

    def _refuse_second_hold(self, user_id: uuid.UUID, event_id: uuid.UUID) -> None:
        held = self.bookings.pending_for(user_id, event_id)
        if held is not None:
            raise ConflictError(
                "You already have an unpaid booking for this event. Pay for it or let it expire.",
                code="PAYMENT_PENDING",
                details={"booking_id": str(held.id)},
            )

    def list_mine(
        self, user_id: uuid.UUID, *, limit: int, offset: int, when: When | None = None
    ) -> tuple[list[Booking], int, int]:
        limit = cap_page_size(limit)
        bookings, total = self.bookings.list_for_user(
            user_id, limit=limit, offset=offset, when=when, now=self.now()
        )
        return bookings, total, limit

    def cancel(self, *, booking_id: uuid.UUID, user_id: uuid.UUID) -> Booking:
        now = self.now()
        cancelled = self.bookings.cancel_if_allowed(booking_id, user_id, now=now)
        if cancelled is None:
            raise self._why_not_cancelled(booking_id, user_id, now)
        tickets, event_id = cancelled
        # Same transaction as the status change, so seats come back exactly once.
        self.bookings.release_seats(booking_id, event_id, tickets)
        return self.bookings.get(booking_id)

    def _why_not_cancelled(
        self, booking_id: uuid.UUID, user_id: uuid.UUID, now: datetime
    ) -> Exception:
        booking = self.bookings.get(booking_id)
        if booking is None:
            return NotFoundError("Booking not found.")
        if booking.user_id != user_id:
            # Same answer as a missing booking, so ids can't be probed.
            return NotFoundError("Booking not found.")
        if booking.status == BookingStatus.CANCELLED:
            return ConflictError("This booking is already cancelled.", code="ALREADY_CANCELLED")
        if booking.status == BookingStatus.PENDING_PAYMENT:
            return ConflictError(
                "This booking isn't paid yet. If you don't pay, it expires on its own.",
                code="PAYMENT_PENDING",
            )
        if booking.status == BookingStatus.EXPIRED:
            return ConflictError(
                "This booking expired before it was paid, so there's nothing to cancel.",
                code="BOOKING_EXPIRED",
            )
        return ConflictError(
            "This event has already started, so the booking can't be cancelled.",
            code="EVENT_STARTED",
        )

    def _why_refused(self, event_id: uuid.UUID, tickets: int, now: datetime) -> Exception:
        """The atomic reservation took nothing; work out which rule stopped it."""
        event = self.events.get_listed(event_id)
        if event is None:
            return NotFoundError("Event not found.")
        if event.starts_at <= now:
            return ConflictError("This event has already started.", code="EVENT_STARTED")
        return ConflictError(
            f"Only {event.seats_available} seats are left for this event.",
            code="NOT_ENOUGH_SEATS",
            details={"requested": tickets, "available": event.seats_available},
        )


def _same_request(
    booking: Booking, event_id: uuid.UUID, tickets: int, seats: list[str] | None
) -> bool:
    """Is this a true repeat of the request that made `booking`?"""
    if booking.event_id != event_id or booking.tickets != tickets:
        return False
    return seats is None or sorted(seats) == sorted(booking.seat_labels or [])
