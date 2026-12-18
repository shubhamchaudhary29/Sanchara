"""Movies from TMDB now_playing. Tests answer TMDB's requests from a fixture; no network."""

import json
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.imports.sources import SourceError, SourceNotConfigured
from app.imports.tmdb import CINEMAS, SHOWTIMES_PER_DAY, TmdbSource

IST = ZoneInfo("Asia/Kolkata")
TODAY = date(2027, 1, 10)
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "tmdb_now_playing.json").read_text())


def fake_tmdb(status: int = 200, body: dict = FIXTURE, seen: list | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=body)

    return httpx.Client(transport=httpx.MockTransport(handler))


def source(**kwargs) -> TmdbSource:
    kwargs.setdefault("http", fake_tmdb())
    return TmdbSource(api_key="test-key", today=TODAY, **kwargs)


def test_asks_tmdb_for_movies_now_playing_in_india() -> None:
    seen: list[httpx.Request] = []

    source(http=fake_tmdb(seen=seen)).fetch()

    (request,) = seen
    assert request.url.host == "api.themoviedb.org"
    assert request.url.path == "/3/movie/now_playing"
    assert request.url.params["region"] == "IN"
    assert request.url.params["api_key"] == "test-key"


def test_each_movie_gets_shows_at_two_cinemas_for_the_next_three_days() -> None:
    drafts = source().fetch()

    titles = {d.name for d in drafts}
    assert titles == {"Sample Action Film", "Sample Drama", "Sample Animation"}
    per_movie = 2 * 3 * SHOWTIMES_PER_DAY
    assert len(drafts) == 3 * per_movie
    days = sorted({d.starts_at.astimezone(IST).date() for d in drafts})
    assert days == [TODAY + timedelta(days=n) for n in (1, 2, 3)]


def test_movie_drafts_have_a_cinema_and_no_route() -> None:
    cinema_names = {c["name"] for c in CINEMAS}
    for d in source().fetch():
        assert d.category == "movie"
        assert d.venue in cinema_names
        assert d.origin is None and d.destination is None and d.arrives_at is None
        assert 150 <= d.ticket_price <= 450
        assert d.seats > 0


def test_generated_shows_are_the_same_on_every_run() -> None:
    assert source().fetch() == source().fetch()


def test_external_ids_point_back_to_the_tmdb_movie() -> None:
    drafts = source().fetch()

    ids = [d.external_id for d in drafts]
    assert len(ids) == len(set(ids))
    assert all(i.split(":")[0] in {"1001", "1002", "1003"} for i in ids)


def test_a_missing_key_is_a_clear_error() -> None:
    with pytest.raises(SourceNotConfigured, match="TMDB_API_KEY"):
        TmdbSource(api_key=None, today=TODAY).fetch()


def test_a_rejected_key_is_a_clear_error() -> None:
    rejected = {"status_code": 7, "status_message": "Invalid API key", "success": False}

    with pytest.raises(SourceError, match="TMDB answered 401"):
        source(http=fake_tmdb(status=401, body=rejected)).fetch()
