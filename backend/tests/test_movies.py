"""Movies grouped by title (one card per film), and an exact-title filter for a movie's page."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.events.models import Event
from app.vendors.models import Vendor
from tests.test_events_search_routes import IST, ist


def show(make_event, title: str, cinema: str, days: int, hour: int = 19, price="250.00", **kw):
    return make_event(
        name=title,
        venue=cinema,
        category="movie",
        starts_at=ist(days, hour),
        ticket_price=Decimal(price),
        **kw,
    )


def movies(client: TestClient, headers: dict, query: str = "") -> dict:
    return client.get(f"/api/movies?{query}", headers=headers).json()


def test_shows_of_one_film_make_one_movie(
    client: TestClient, user_headers: dict, make_event
) -> None:
    show(make_event, "Ikkis", "PVR Citywalk", 2, price="300.00")
    show(make_event, "Ikkis", "INOX Nariman", 1, hour=21, price="220.00")
    show(make_event, "ikkis", "PVR Citywalk", 3)
    show(make_event, "Dhurandhar", "PVR Citywalk", 1)

    body = movies(client, user_headers)

    assert body["total"] == 2
    by_title = {m["title"].lower(): m for m in body["items"]}
    ikkis = by_title["ikkis"]
    assert (ikkis["shows"], ikkis["cinemas"], ikkis["from_price"]) == (3, 2, "220.00")
    assert datetime.fromisoformat(ikkis["next_show"]).astimezone(IST).hour == 21


def test_pagination_counts_movies_not_shows(
    client: TestClient, user_headers: dict, make_event
) -> None:
    for title in ("A", "B", "C"):
        for day in (1, 2):
            show(make_event, title, "Hall", day)

    page = movies(client, user_headers, "limit=2&offset=0")

    assert (page["total"], len(page["items"])) == (3, 2)
    assert len(movies(client, user_headers, "limit=2&offset=2")["items"]) == 1


def test_started_deleted_and_suspended_shows_are_left_out(
    client: TestClient, user_headers: dict, make_event, make_vendor, db_session: Session
) -> None:
    gone = show(make_event, "Gone", "Hall", 1)
    db_session.execute(
        update(Event).where(Event.id == gone.id).values(deleted_at=datetime.now(UTC))
    )
    vendor, vendor_headers = make_vendor("verified", categories=["movie"])
    client.post(
        "/api/vendor/listings",
        json={
            "code": "V-MOV",
            "name": "Suspended Film",
            "venue": "Small Hall",
            "category": "movie",
            "starts_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
            "ticket_price": "200.00",
            "seats_available": 50,
        },
        headers=vendor_headers,
    )
    db_session.execute(update(Vendor).where(Vendor.id == vendor.id).values(status="suspended"))
    show(make_event, "Showing", "Hall", 1)
    trip = make_event(category="bus")

    titles = [m["title"] for m in movies(client, user_headers)["items"]]

    assert titles == ["Showing"]
    assert trip.name not in titles


def test_the_movie_filter_matches_the_exact_title_and_date(
    client: TestClient, user_headers: dict, make_event
) -> None:
    show(make_event, "Dune", "PVR", 2)
    show(make_event, "Dune", "INOX", 3)
    show(make_event, "Dune: Part Two", "PVR", 2)
    day = (datetime.now(IST) + timedelta(days=2)).date().isoformat()

    found = client.get(f"/api/events/search?movie=dune&date={day}", headers=user_headers).json()

    assert [(e["name"], e["venue"]) for e in found["items"]] == [("Dune", "PVR")]


def test_movies_can_be_searched_by_part_of_the_title(
    client: TestClient, user_headers: dict, make_event
) -> None:
    show(make_event, "Dhurandhar", "PVR", 1)
    show(make_event, "Ikkis", "PVR", 1)

    assert [m["title"] for m in movies(client, user_headers, "q=dhur")["items"]] == ["Dhurandhar"]
