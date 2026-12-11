"""GET /api/events: upcoming events, soonest first, paginated."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient


def test_lists_only_upcoming_events_that_are_not_deleted(
    client: TestClient, user_headers: dict, make_event
) -> None:
    upcoming = make_event(days=3, name="Upcoming")
    make_event(days=-1, name="Already happened")
    make_event(days=5, name="Deleted", deleted_at=datetime.now(UTC))

    response = client.get("/api/events", headers=user_headers)

    assert response.status_code == 200
    body = response.json()
    assert [e["name"] for e in body["items"]] == ["Upcoming"]
    assert body["items"][0]["id"] == str(upcoming.id)
    assert body["total"] == 1


def test_events_are_sorted_soonest_first(
    client: TestClient, user_headers: dict, make_event
) -> None:
    make_event(days=10, name="Later")
    make_event(days=1, name="Tomorrow")
    make_event(days=5, name="Middle")

    names = [e["name"] for e in client.get("/api/events", headers=user_headers).json()["items"]]

    assert names == ["Tomorrow", "Middle", "Later"]


def test_pagination_uses_limit_and_offset(
    client: TestClient, user_headers: dict, make_event
) -> None:
    for day in range(1, 6):
        make_event(days=day, name=f"Day {day}")

    body = client.get("/api/events?limit=2&offset=2", headers=user_headers).json()

    assert [e["name"] for e in body["items"]] == ["Day 3", "Day 4"]
    assert body["total"] == 5
    assert body["limit"] == 2
    assert body["offset"] == 2


def test_limit_is_capped_at_100(client: TestClient, user_headers: dict) -> None:
    body = client.get("/api/events?limit=5000", headers=user_headers).json()

    assert body["limit"] == 100


def test_can_book_is_false_when_sold_out(
    client: TestClient, user_headers: dict, make_event
) -> None:
    make_event(days=2, seats=0, name="Sold out")
    make_event(days=3, seats=4, name="Available")

    items = client.get("/api/events", headers=user_headers).json()["items"]

    assert {e["name"]: e["can_book"] for e in items} == {"Sold out": False, "Available": True}


def test_listing_events_requires_login(client: TestClient) -> None:
    assert client.get("/api/events").status_code == 401
