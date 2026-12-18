"""Flights from Duffel test mode. Duffel is answered from a fixture; no network."""

import json
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.imports.duffel import DuffelSource
from app.imports.sources import SourceError, SourceNotConfigured

IST = ZoneInfo("Asia/Kolkata")
TODAY = date(2027, 1, 10)
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "duffel_offer_request.json").read_text())


def fake_duffel(status: int = 200, body: dict = FIXTURE, seen: list | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=body)

    return httpx.Client(transport=httpx.MockTransport(handler))


def source(**kwargs) -> DuffelSource:
    kwargs.setdefault("http", fake_duffel())
    return DuffelSource(
        token="duffel_test_abc", today=TODAY, routes=[("DEL", "BOM")], days=1, **kwargs
    )


def test_searches_one_way_economy_offers_for_each_route_and_day() -> None:
    seen: list[httpx.Request] = []

    DuffelSource(
        token="duffel_test_abc",
        today=TODAY,
        routes=[("DEL", "BOM"), ("BLR", "HYD")],
        days=2,
        http=fake_duffel(seen=seen),
    ).fetch()

    assert len(seen) == 4
    first = seen[0]
    assert first.method == "POST"
    assert first.url.host == "api.duffel.com"
    assert first.url.path == "/air/offer_requests"
    assert first.url.params["return_offers"] == "true"
    assert first.headers["Authorization"] == "Bearer duffel_test_abc"
    assert first.headers["Duffel-Version"] == "v2"
    body = json.loads(first.content)["data"]
    assert body["slices"] == [
        {"origin": "DEL", "destination": "BOM", "departure_date": "2027-01-11"}
    ]
    assert body["passengers"] == [{"type": "adult"}]
    assert body["cabin_class"] == "economy"


def test_each_direct_flight_becomes_one_listing() -> None:
    drafts = source().fetch()

    assert sorted(d.name for d in drafts) == ["ZZ 2134 Delhi to Mumbai", "ZZ 2290 Delhi to Mumbai"]


def test_two_fares_for_the_same_flight_collapse_to_one_listing() -> None:
    ids = [d.external_id for d in source().fetch()]

    assert ids.count("ZZ2134:2027-01-11:DEL-BOM") == 1
    assert len(ids) == len(set(ids))


def test_a_flight_keeps_its_airports_times_and_flight_number() -> None:
    flight = next(d for d in source().fetch() if "2290" in d.name)

    assert flight.category == "flight"
    assert flight.origin == "Delhi"
    assert flight.destination == "Mumbai"
    assert flight.venue == "Indira Gandhi International Airport (DEL)"
    assert flight.operator == "Duffel Airways (test airline)"
    assert flight.starts_at.astimezone(IST).strftime("%Y-%m-%d %H:%M") == "2027-01-11 21:45"
    assert flight.arrives_at.astimezone(IST).strftime("%Y-%m-%d %H:%M") == "2027-01-12 00:05"


def test_prices_are_generated_in_rupees_not_copied_from_the_test_fare() -> None:
    for flight in source().fetch():
        assert 2500 <= flight.ticket_price <= 9000
        assert flight.ticket_price == flight.ticket_price.to_integral_value()


def test_a_missing_token_is_a_clear_error() -> None:
    with pytest.raises(SourceNotConfigured, match="DUFFEL_TOKEN"):
        DuffelSource(token=None, today=TODAY).fetch()


def test_a_rejected_token_is_a_clear_error() -> None:
    rejected = {"errors": [{"title": "Unauthorized", "message": "The access token is invalid"}]}

    with pytest.raises(SourceError, match="Duffel answered 401: The access token is invalid"):
        source(http=fake_duffel(status=401, body=rejected)).fetch()
