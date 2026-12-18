"""All SQL for events."""

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Protocol
from zoneinfo import ZoneInfo

from sqlalchemy import Select, exists, func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.events.models import Event
from app.events.schemas import EventFilters

IST = ZoneInfo("Asia/Kolkata")


class EventStore(Protocol):
    def add(self, event: Event) -> Event: ...
    def get_active(
        self, event_id: uuid.UUID, *, vendor_id: uuid.UUID | None = None
    ) -> Event | None: ...
    def get_listed(self, event_id: uuid.UUID) -> Event | None: ...
    def list_for_vendor(
        self, vendor_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[Event], int]: ...
    def save(self, event: Event) -> Event: ...
    def reserve_seats(
        self, event_id: uuid.UUID, tickets: int, *, now: datetime
    ) -> Decimal | None: ...
    def add_seats(
        self, event_id: uuid.UUID, seats: int, *, vendor_id: uuid.UUID | None = None
    ) -> bool: ...
    def soft_delete_if_unbooked(
        self, event_id: uuid.UUID, *, now: datetime, vendor_id: uuid.UUID | None = None
    ) -> bool: ...
    def search(
        self, *, now: datetime, filters: EventFilters, limit: int, offset: int
    ) -> tuple[list[Event], int]: ...
    def list_upcoming(
        self, *, now: datetime, limit: int, offset: int
    ) -> tuple[list[Event], int]: ...


def _code_taken() -> ConflictError:
    return ConflictError("An event with this code already exists.", code="EVENT_CODE_TAKEN")


class EventRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, event: Event) -> Event:
        try:
            # The unique constraint decides, so two admins can't create the same code at once.
            with self.session.begin_nested():
                self.session.add(event)
                self.session.flush()
        except IntegrityError as exc:
            raise _code_taken() from exc
        return event

    def _page(self, query: Select, *, limit: int, offset: int) -> tuple[list[Event], int]:
        total = self.session.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = self.session.scalars(
            query.order_by(Event.starts_at, Event.id).limit(limit).offset(offset)
        ).all()
        return list(rows), total

    @staticmethod
    def _upcoming(now: datetime) -> Select:
        return select(Event).where(
            Event.deleted_at.is_(None), Event.starts_at > now, _seller_is_active()
        )

    def list_upcoming(self, *, now: datetime, limit: int, offset: int) -> tuple[list[Event], int]:
        return self._page(self._upcoming(now), limit=limit, offset=offset)

    def movies(
        self, *, now: datetime, q: str | None, limit: int, offset: int
    ) -> tuple[list[dict], int]:
        """Upcoming shows grouped by title (any case): one row per film, soonest film first."""
        shows = self._upcoming(now).where(Event.category == "movie")
        if q:
            shows = shows.where(_contains(Event.name, q))
        shows = shows.subquery()
        key = func.lower(shows.c.name)
        grouped = select(
            func.min(shows.c.name).label("title"),
            func.min(shows.c.starts_at).label("next_show"),
            func.min(shows.c.ticket_price).label("from_price"),
            func.count().label("shows"),
            func.count(func.distinct(shows.c.venue)).label("cinemas"),
        ).group_by(key)
        total = self.session.scalar(select(func.count()).select_from(grouped.subquery())) or 0
        rows = self.session.execute(
            grouped.order_by(func.min(shows.c.starts_at), key).limit(limit).offset(offset)
        )
        return [dict(r._mapping) for r in rows], total

    def get_active(
        self, event_id: uuid.UUID, *, vendor_id: uuid.UUID | None = None
    ) -> Event | None:
        """An event that hasn't been soft-deleted (and, with vendor_id, belongs to that vendor)."""
        query = select(Event).where(Event.id == event_id, Event.deleted_at.is_(None))
        return self.session.scalar(_owned_by(query, vendor_id))

    def get_listed(self, event_id: uuid.UUID) -> Event | None:
        """An event the public can see: not deleted, and not from a suspended vendor."""
        return self.session.scalar(
            select(Event).where(
                Event.id == event_id, Event.deleted_at.is_(None), _seller_is_active()
            )
        )

    def list_for_vendor(
        self, vendor_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[Event], int]:
        query = select(Event).where(Event.vendor_id == vendor_id, Event.deleted_at.is_(None))
        return self._page(query, limit=limit, offset=offset)

    def save(self, event: Event) -> Event:
        try:
            with self.session.begin_nested():
                self.session.flush()
        except IntegrityError as exc:
            raise _code_taken() from exc
        self.session.refresh(event)
        return event

    def search(
        self, *, now: datetime, filters: EventFilters, limit: int, offset: int
    ) -> tuple[list[Event], int]:
        query = self._upcoming(now)
        text_filters = (
            (Event.name, filters.q),
            (Event.venue, filters.venue),
            (Event.origin, filters.origin),
            (Event.destination, filters.destination),
        )
        for column, value in text_filters:
            if value:
                query = query.where(_contains(column, value))
        if filters.category:
            query = query.where(Event.category == filters.category)
        if filters.movie:
            query = query.where(func.lower(Event.name) == filters.movie.strip().lower())
        if filters.on_date:
            day = datetime.combine(filters.on_date, datetime.min.time(), tzinfo=IST)
            query = query.where(Event.starts_at >= day, Event.starts_at < day + timedelta(days=1))
        if filters.date_from:
            start = datetime.combine(filters.date_from, datetime.min.time(), tzinfo=IST)
            query = query.where(Event.starts_at >= start)
        if filters.date_to:
            # Inclusive of the whole "to" day in IST.
            end = datetime.combine(filters.date_to, datetime.min.time(), tzinfo=IST)
            query = query.where(Event.starts_at < end + timedelta(days=1))
        if filters.min_price is not None:
            query = query.where(Event.ticket_price >= filters.min_price)
        if filters.max_price is not None:
            query = query.where(Event.ticket_price <= filters.max_price)
        return self._page(query, limit=limit, offset=offset)

    def reserve_seats(self, event_id: uuid.UUID, tickets: int, *, now: datetime) -> Decimal | None:
        """Check and take the seats in ONE statement. Returns the ticket price, or None if refused.

        Postgres row-locks the event for the duration of this UPDATE, so concurrent bookings for
        the same event queue up behind each other and each sees the seats the previous one left.
        """
        price = self.session.scalar(_reserve_seats_statement(event_id, tickets, now))
        # Objects already loaded in this session must not keep a stale seat count.
        self.session.expire_all()
        return price

    def add_seats(
        self, event_id: uuid.UUID, seats: int, *, vendor_id: uuid.UUID | None = None
    ) -> bool:
        """Atomic increment (seats = seats + n), so it can't clash with a booking in flight."""
        updated = self.session.scalar(
            _owned_by(update(Event), vendor_id)
            .where(Event.id == event_id, Event.deleted_at.is_(None))
            .values(
                seats_available=Event.seats_available + seats,
                seat_capacity=Event.seat_capacity + seats,
            )
            .returning(Event.id)
            .execution_options(synchronize_session=False)
        )
        self.session.expire_all()
        return updated is not None

    def soft_delete_if_unbooked(
        self, event_id: uuid.UUID, *, now: datetime, vendor_id: uuid.UUID | None = None
    ) -> bool:
        """Mark deleted in one statement, only if no live booking exists. True if deleted.

        Live means confirmed, or pending payment (a payment could still confirm it).
        """
        live = exists(
            select(text("1"))
            .select_from(text("bookings"))
            .where(
                text(
                    "bookings.event_id = events.id "
                    "AND bookings.status IN ('pending_payment', 'confirmed')"
                )
            )
        )
        deleted = self.session.scalar(
            _owned_by(update(Event), vendor_id)
            .where(Event.id == event_id, Event.deleted_at.is_(None), ~live)
            .values(deleted_at=now)
            .returning(Event.id)
            .execution_options(synchronize_session=False)
        )
        self.session.expire_all()
        return deleted is not None


def _seller_is_active():
    """A platform listing, or a vendor's listing while that vendor is verified."""
    return or_(
        Event.vendor_id.is_(None),
        exists(
            select(text("1"))
            .select_from(text("vendors"))
            .where(text("vendors.id = events.vendor_id AND vendors.status = 'verified'"))
        ),
    )


def _owned_by(statement, vendor_id: uuid.UUID | None):
    """Ownership is part of the statement itself, never a separate check in Python."""
    return statement if vendor_id is None else statement.where(Event.vendor_id == vendor_id)


def _reserve_seats_statement(event_id: uuid.UUID, tickets: int, now: datetime):
    return (
        update(Event)
        .where(
            Event.id == event_id,
            Event.deleted_at.is_(None),
            Event.starts_at > now,
            Event.seats_available >= tickets,
            # A suspended vendor's listing can't be booked, even by id.
            _seller_is_active(),
        )
        .values(seats_available=Event.seats_available - tickets)
        .returning(Event.ticket_price)
        .execution_options(synchronize_session=False)
    )


def _contains(column, value: str):
    """Case-insensitive partial match, with the user's text taken literally."""
    return column.ilike(f"%{_escape_like(value)}%", escape="\\")


def _escape_like(text: str) -> str:
    """Treat %, _ and \\ in user input as literal characters, not wildcards."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
