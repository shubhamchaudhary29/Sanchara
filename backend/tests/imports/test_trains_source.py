"""Trains from the Indian Railways timetable CSV published on data.gov.in."""

from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.imports.sources import SourceNotConfigured
from app.imports.trains_csv import TrainsCsvSource

IST = ZoneInfo("Asia/Kolkata")
TODAY = date(2027, 1, 10)
FIXTURE = Path(__file__).parent / "fixtures" / "train_timetable.csv"


def drafts_for(train_no: str):
    source = TrainsCsvSource(path=FIXTURE, today=TODAY)
    return [d for d in source.fetch() if d.external_id.startswith(f"{train_no}:")]


def test_each_train_runs_once_a_day_for_the_next_seven_days() -> None:
    rajdhani = drafts_for("12951")

    days = [d.starts_at.astimezone(IST).date() for d in rajdhani]
    assert days == [TODAY + timedelta(days=n) for n in range(1, 8)]


def test_a_train_goes_from_its_first_stop_to_its_last() -> None:
    first = drafts_for("12002")[0]

    assert first.category == "train"
    assert first.name == "12002 Bhopal Shatabdi"
    assert first.origin == "New Delhi"
    assert first.destination == "Rani Kamalapati"
    assert first.venue == "New Delhi (NDLS)"
    assert first.operator == "Indian Railways"
    assert first.starts_at.astimezone(IST).strftime("%H:%M") == "06:00"
    assert first.arrives_at.astimezone(IST).strftime("%H:%M") == "14:25"
    assert first.arrives_at.date() == first.starts_at.date()


def test_an_overnight_arrival_rolls_to_the_next_day() -> None:
    first = drafts_for("12951")[0]

    departs = first.starts_at.astimezone(IST)
    arrives = first.arrives_at.astimezone(IST)
    assert departs.strftime("%H:%M") == "16:55"
    assert arrives.strftime("%H:%M") == "08:35"
    assert arrives.date() == departs.date() + timedelta(days=1)


def test_price_grows_with_distance_and_is_stable() -> None:
    rajdhani, shatabdi = drafts_for("12951")[0], drafts_for("12002")[0]

    assert rajdhani.ticket_price > shatabdi.ticket_price >= 1
    assert drafts_for("12951") == drafts_for("12951")


def test_bad_rows_are_skipped_and_counted() -> None:
    source = TrainsCsvSource(path=FIXTURE, today=TODAY)

    drafts = source.fetch()

    assert {d.external_id.split(":")[0] for d in drafts} == {"12951", "12002"}
    assert source.bad_rows == 2


def test_a_missing_file_says_where_to_get_it(tmp_path: Path) -> None:
    with pytest.raises(SourceNotConfigured, match="data.gov.in"):
        TrainsCsvSource(path=tmp_path / "nope.csv", today=TODAY).fetch()

    with pytest.raises(SourceNotConfigured, match="TRAINS_CSV"):
        TrainsCsvSource(path=None, today=TODAY).fetch()
