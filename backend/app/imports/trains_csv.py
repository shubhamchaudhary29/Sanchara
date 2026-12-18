"""Trains from the Indian Railways timetable CSV published on data.gov.in (TRAINS_CSV).

Real: train number and name, stations, departure and arrival times, distance.
Generated: the dates (the file has no running days, so every train runs daily for the next
7 days), price (from distance) and seats.
"""

import csv
import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from app.imports.sources import ListingDraft, SourceNotConfigured, stable_number

IST = ZoneInfo("Asia/Kolkata")
UTC = ZoneInfo("UTC")
DAYS_AHEAD = 7
DOWNLOAD_HINT = (
    "Download the Indian Railways time table CSV from data.gov.in "
    "(catalog: indian-railways-train-time-table) and set TRAINS_CSV to its path."
)

# The file's headers vary in case and punctuation ("Train No.", "train Name"), so match loosely.
COLUMNS = {
    "train_no": ("trainno", "trainnumber"),
    "train_name": ("trainname",),
    "seq": ("islno", "seq", "sequence", "sno"),
    "station_code": ("stationcode",),
    "station_name": ("stationname",),
    "arrival": ("arrivaltime",),
    "departure": ("departuretime",),
    "distance": ("distance",),
}


def _key(header: str) -> str:
    return re.sub(r"[^a-z]", "", header.lower())


def _title(name: str) -> str:
    return " ".join(word.capitalize() for word in name.strip().split())


def _time(value: str) -> time:
    return datetime.strptime(value.strip(), "%H:%M:%S").time()


class TrainsCsvSource:
    name = "trains_csv"

    def __init__(
        self, path: Path | str | None, today: date | None = None, limit: int | None = None
    ):
        self.path = Path(path) if path else None
        self.today = today or datetime.now(IST).date()
        self.limit = limit
        self.bad_rows = 0

    def fetch(self) -> list[ListingDraft]:
        if self.path is None:
            raise SourceNotConfigured(f"Set TRAINS_CSV. {DOWNLOAD_HINT}")
        if not self.path.exists():
            raise SourceNotConfigured(f"{self.path} doesn't exist. {DOWNLOAD_HINT}")
        trains = self._read_stops()
        if self.limit:
            trains = dict(list(trains.items())[: self.limit])
        return [d for number, stops in trains.items() for d in self._runs(number, stops)]

    def _read_stops(self) -> dict[str, list[dict]]:
        """Stops per train, in route order. Rows that can't be read are counted and skipped."""
        trains: dict[str, list[dict]] = {}
        self.bad_rows = 0
        with self.path.open(newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            columns = {}
            for header in reader.fieldnames or []:
                for name, aliases in COLUMNS.items():
                    if _key(header) in aliases:
                        columns[name] = header
            for row in reader:
                try:
                    number = row[columns["train_no"]].strip().strip("'\"")
                    if not number:
                        raise ValueError("no train number")
                    stop = {
                        "name": row[columns["train_name"]],
                        "seq": int(row[columns["seq"]]),
                        "code": row[columns["station_code"]].strip(),
                        "station": row[columns["station_name"]],
                        "arrival": _time(row[columns["arrival"]]),
                        "departure": _time(row[columns["departure"]]),
                        "distance": int(float(row[columns["distance"]] or 0)),
                    }
                except (KeyError, ValueError):
                    self.bad_rows += 1
                    continue
                trains.setdefault(number, []).append(stop)
        return {n: sorted(s, key=lambda stop: stop["seq"]) for n, s in trains.items() if len(s) > 1}

    def _runs(self, number: str, stops: list[dict]) -> list[ListingDraft]:
        first, last = stops[0], stops[-1]
        # The file has no day numbers: each time the clock goes backwards, a day has passed.
        days, clock = 0, first["departure"]
        for stop in stops[1:]:
            for moment in (stop["arrival"], stop["departure"]):
                if stop is last and moment is stop["departure"]:
                    continue
                if moment < clock:
                    days += 1
                clock = moment
        price = Decimal(max(150, round(last["distance"] * Decimal("1.6"))))
        drafts = []
        for offset in range(1, DAYS_AHEAD + 1):
            day = self.today + timedelta(days=offset)
            departs = datetime.combine(day, first["departure"], tzinfo=IST)
            arrives = datetime.combine(day + timedelta(days=days), last["arrival"], tzinfo=IST)
            external_id = f"{number}:{day.isoformat()}"
            drafts.append(
                ListingDraft(
                    external_id=external_id,
                    name=f"{number} {_title(first['name'])}"[:200],
                    venue=f"{_title(first['station'])} ({first['code']})"[:200],
                    category="train",
                    starts_at=departs.astimezone(UTC),
                    arrives_at=arrives.astimezone(UTC),
                    origin=_title(first["station"])[:120],
                    destination=_title(last["station"])[:120],
                    operator="Indian Railways",
                    ticket_price=price,
                    seats=stable_number(number, 300, 600),
                )
            )
        return drafts
