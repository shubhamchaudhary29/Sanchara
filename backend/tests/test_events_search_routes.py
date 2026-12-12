"""GET /api/events/search: route and single-day filters for trains, buses and flights."""

from datetime import UTC, datetime, timedelta, timezone

from fastapi.testclient import TestClient

from tests.test_events_search import names

IST = timezone(timedelta(hours=5, minutes=30))


def ist(days: int, hour: int, minute: int = 0) -> datetime:
    """A time `days` from today, at hour:minute IST."""
    today = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    return (today + timedelta(days=days)).replace(hour=hour, minute=minute).astimezone(UTC)


def trip(make_event, name: str, origin: str, destination: str, starts: datetime, **fields):
    return make_event(
        name=name,
        category=fields.pop("category", "train"),
        origin=origin,
        destination=destination,
        starts_at=starts,
        arrives_at=starts + timedelta(hours=6),
        **fields,
    )


def test_filter_by_category_returns_only_that_category(
    client: TestClient, user_headers: dict, make_event
) -> None:
    trip(make_event, "Rajdhani", "New Delhi", "Mumbai", ist(5, 17))
    trip(make_event, "Volvo", "Delhi", "Jaipur", ist(5, 23), category="bus")
    trip(make_event, "6E 2134", "Delhi", "Bengaluru", ist(5, 8), category="flight")
    make_event(name="Ikkis", category="movie")

    assert names(client, user_headers, "category=flight") == ["6E 2134"]
    assert names(client, user_headers, "category=movie") == ["Ikkis"]


def test_origin_and_destination_match_ignoring_case(
    client: TestClient, user_headers: dict, make_event
) -> None:
    trip(make_event, "Rajdhani", "New Delhi", "Mumbai Central", ist(5, 17))
    trip(make_event, "Shatabdi", "New Delhi", "Bhopal", ist(5, 6))
    trip(make_event, "Duronto", "Mumbai Central", "New Delhi", ist(5, 23))

    assert names(client, user_headers, "origin=delhi") == ["Rajdhani", "Shatabdi"]
    assert names(client, user_headers, "destination=MUMBAI") == ["Rajdhani"]


def test_date_returns_departures_on_that_ist_day_only(
    client: TestClient, user_headers: dict, make_event
) -> None:
    trip(make_event, "Early", "Delhi", "Agra", ist(5, 0, 30))  # 19:00 UTC the day before
    trip(make_event, "Late", "Delhi", "Agra", ist(5, 23, 45))
    trip(make_event, "Next day", "Delhi", "Agra", ist(6, 0, 15))
    day = (datetime.now(IST) + timedelta(days=5)).date().isoformat()

    assert names(client, user_headers, f"date={day}") == ["Early", "Late"]


def test_route_and_date_filters_combine(client: TestClient, user_headers: dict, make_event) -> None:
    trip(make_event, "Match", "New Delhi", "Jaipur", ist(5, 9), category="bus")
    trip(make_event, "Wrong day", "New Delhi", "Jaipur", ist(6, 9), category="bus")
    trip(make_event, "Wrong place", "New Delhi", "Agra", ist(5, 9), category="bus")
    trip(make_event, "Wrong kind", "New Delhi", "Jaipur", ist(5, 9), category="train")
    day = (datetime.now(IST) + timedelta(days=5)).date().isoformat()

    found = names(client, user_headers, f"category=bus&origin=delhi&destination=jaipur&date={day}")

    assert found == ["Match"]
