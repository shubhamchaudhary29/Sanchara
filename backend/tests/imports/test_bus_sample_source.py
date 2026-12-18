"""The bus sample source: routes from a file in the repo, departures generated for the next week."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.imports.bus_sample import BusSampleSource

IST = ZoneInfo("Asia/Kolkata")
TODAY = date(2027, 1, 10)


def test_every_route_departs_once_a_day_for_the_next_seven_days() -> None:
    source = BusSampleSource(today=TODAY)

    drafts = source.fetch()

    routes = {(d.origin, d.destination) for d in drafts}
    assert len(drafts) == len(routes) * 7
    days = sorted({d.starts_at.astimezone(IST).date() for d in drafts})
    assert days == [TODAY + timedelta(days=n) for n in range(1, 8)]


def test_drafts_are_complete_buses() -> None:
    for d in BusSampleSource(today=TODAY).fetch():
        assert d.category == "bus"
        assert d.origin and d.destination and d.operator and d.venue
        assert d.starts_at.tzinfo is not None
        assert d.arrives_at > d.starts_at
        assert d.ticket_price >= 1
        assert d.seats > 0


def test_external_ids_are_unique_and_stable() -> None:
    first = BusSampleSource(today=TODAY).fetch()
    again = BusSampleSource(today=TODAY).fetch()

    ids = [d.external_id for d in first]
    assert len(ids) == len(set(ids))
    assert first == again


def test_departures_are_in_ist_on_the_hour_or_half_hour() -> None:
    for d in BusSampleSource(today=TODAY).fetch():
        local = d.starts_at.astimezone(IST)
        assert local.minute in (0, 30)
        assert d.starts_at.utcoffset() == datetime.now(UTC).utcoffset()
