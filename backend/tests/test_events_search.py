"""GET /api/events/search: optional filters, combined with AND, upcoming events only."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

IST = timezone(timedelta(hours=5, minutes=30))


def names(client: TestClient, headers: dict, query: str) -> list[str]:
    response = client.get(f"/api/events/search?{query}", headers=headers)
    assert response.status_code == 200, response.text
    return sorted(e["name"] for e in response.json()["items"])


def test_search_by_name_is_a_case_insensitive_partial_match(
    client: TestClient, user_headers: dict, make_event
) -> None:
    make_event(name="Coldplay Live")
    make_event(name="Arijit Singh Live")

    assert names(client, user_headers, "q=cold") == ["Coldplay Live"]


def test_search_by_venue(client: TestClient, user_headers: dict, make_event) -> None:
    make_event(name="A", venue="JLN Stadium, Delhi")
    make_event(name="B", venue="NSCI Dome, Mumbai")

    assert names(client, user_headers, "venue=mumbai") == ["B"]


def test_search_by_category(client: TestClient, user_headers: dict, make_event) -> None:
    make_event(name="Gig", category="concert")
    make_event(name="Match", category="sports")

    assert names(client, user_headers, "category=sports") == ["Match"]


def test_search_by_date_range_uses_ist_calendar_days(
    client: TestClient, user_headers: dict, make_event
) -> None:
    make_event(name="Late on the 20th IST", starts_at=datetime(2027, 1, 20, 23, 30, tzinfo=IST))
    make_event(name="Early on the 21st IST", starts_at=datetime(2027, 1, 21, 0, 30, tzinfo=IST))
    make_event(name="On the 25th", starts_at=datetime(2027, 1, 25, 18, 0, tzinfo=IST))

    assert names(client, user_headers, "from=2027-01-20&to=2027-01-20") == ["Late on the 20th IST"]
    assert names(client, user_headers, "from=2027-01-21") == [
        "Early on the 21st IST",
        "On the 25th",
    ]


def test_search_by_price_range_is_inclusive(
    client: TestClient, user_headers: dict, make_event
) -> None:
    make_event(name="Cheap", ticket_price=Decimal("199.00"))
    make_event(name="Mid", ticket_price=Decimal("500.00"))
    make_event(name="Pricey", ticket_price=Decimal("5000.00"))

    assert names(client, user_headers, "min_price=500&max_price=5000") == ["Mid", "Pricey"]


def test_filters_combine_with_and(client: TestClient, user_headers: dict, make_event) -> None:
    make_event(name="Delhi concert", venue="Delhi", category="concert")
    make_event(name="Delhi match", venue="Delhi", category="sports")
    make_event(name="Mumbai concert", venue="Mumbai", category="concert")

    assert names(client, user_headers, "venue=delhi&category=concert") == ["Delhi concert"]


def test_search_never_returns_past_or_deleted_events(
    client: TestClient, user_headers: dict, make_event
) -> None:
    make_event(name="Show", days=-2)
    make_event(name="Show", days=3, deleted_at=datetime.now(IST))
    make_event(name="Show", days=4)

    assert names(client, user_headers, "q=show") == ["Show"]


def test_reversed_ranges_and_unknown_category_return_422(
    client: TestClient, user_headers: dict
) -> None:
    for query in (
        "from=2027-02-10&to=2027-02-01",
        "min_price=900&max_price=100",
        "category=circus",
    ):
        response = client.get(f"/api/events/search?{query}", headers=user_headers)
        assert response.status_code == 422, query
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
