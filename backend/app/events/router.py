import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.auth.dependencies import AdminUser, CurrentUser
from app.core.db import DbSession
from app.events.models import Event
from app.events.repository import EventRepository
from app.events.schemas import (
    AddSeatsRequest,
    Category,
    EventCreate,
    EventFilters,
    EventOut,
    EventPage,
    EventUpdate,
    MovieOut,
    MoviePage,
)
from app.events.service import EventService

router = APIRouter(prefix="/api/events", tags=["events"])
movies_router = APIRouter(prefix="/api", tags=["events"])


def _service(db: DbSession) -> EventService:
    return EventService(EventRepository(db))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=EventOut)
def create_event(body: EventCreate, db: DbSession, _: AdminUser) -> EventOut:
    return EventOut.model_validate(_service(db).create(body))


def _page(events: list[Event], total: int, limit: int, offset: int) -> EventPage:
    return EventPage(
        items=[EventOut.model_validate(e) for e in events],
        total=total,
        limit=limit,
        offset=offset,
    )


Limit = Annotated[int, Query(ge=1, description="Page size; values above 100 are capped at 100.")]
Offset = Annotated[int, Query(ge=0)]


@router.get("", response_model=EventPage)
def list_events(db: DbSession, _: CurrentUser, limit: Limit = 20, offset: Offset = 0) -> EventPage:
    events, total, applied_limit = _service(db).list_upcoming(limit=limit, offset=offset)
    return _page(events, total, applied_limit, offset)


@router.get("/search", response_model=EventPage)
def search_events(
    db: DbSession,
    _: CurrentUser,
    q: Annotated[str | None, Query(max_length=100, description="Part of the name")] = None,
    venue: Annotated[str | None, Query(max_length=100)] = None,
    category: Category | None = None,
    origin: Annotated[str | None, Query(max_length=100, description="Part of the origin")] = None,
    destination: Annotated[str | None, Query(max_length=100)] = None,
    on_date: Annotated[date | None, Query(alias="date", description="One IST day")] = None,
    movie: Annotated[str | None, Query(max_length=200, description="Exact title")] = None,
    date_from: Annotated[date | None, Query(alias="from", description="IST date")] = None,
    date_to: Annotated[date | None, Query(alias="to", description="IST date, inclusive")] = None,
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> EventPage:
    filters = EventFilters(
        q=q,
        venue=venue,
        category=category,
        origin=origin,
        destination=destination,
        on_date=on_date,
        movie=movie,
        date_from=date_from,
        date_to=date_to,
        min_price=min_price,
        max_price=max_price,
    )
    events, total, applied_limit = _service(db).search(filters, limit=limit, offset=offset)
    return _page(events, total, applied_limit, offset)


@router.put("/{event_id}", response_model=EventOut)
def update_event(event_id: uuid.UUID, body: EventUpdate, db: DbSession, _: AdminUser) -> EventOut:
    return EventOut.model_validate(_service(db).update(event_id, body))


@router.post("/{event_id}/add-seats", response_model=EventOut)
def add_seats(event_id: uuid.UUID, body: AddSeatsRequest, db: DbSession, _: AdminUser) -> EventOut:
    return EventOut.model_validate(_service(db).add_seats(event_id, body.seats))


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(event_id: uuid.UUID, db: DbSession, _: AdminUser) -> Response:
    _service(db).delete(event_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@movies_router.get("/movies", response_model=MoviePage)
def list_movies(
    db: DbSession,
    _: CurrentUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1)] = 24,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MoviePage:
    items, total, applied = _service(db).movies(q=q, limit=limit, offset=offset)
    return MoviePage(
        items=[MovieOut(**m) for m in items], total=total, limit=applied, offset=offset
    )
