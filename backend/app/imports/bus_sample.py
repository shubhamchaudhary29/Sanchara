"""Buses from a sample routes file in the repo (no free public bus API exists for India).

Real: nothing beyond the city names. Generated: departures for the next 7 days, price, seats.
"""

import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from app.imports.sources import ListingDraft, stable_number

IST = ZoneInfo("Asia/Kolkata")
ROUTES_FILE = Path(__file__).parent / "data" / "bus_routes.json"
DAYS_AHEAD = 7


class BusSampleSource:
    name = "bus_sample"

    def __init__(self, today: date | None = None, routes_file: Path = ROUTES_FILE) -> None:
        self.today = today or datetime.now(IST).date()
        self.routes = json.loads(routes_file.read_text())["routes"]

    def fetch(self) -> list[ListingDraft]:
        drafts = []
        for route in self.routes:
            hour, minute = (int(part) for part in route["departs"].split(":"))
            for offset in range(1, DAYS_AHEAD + 1):
                day = self.today + timedelta(days=offset)
                external_id = f"{route['id']}:{day.isoformat()}"
                departs = datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)
                low, high = route["price"]
                drafts.append(
                    ListingDraft(
                        external_id=external_id,
                        name=route["name"],
                        venue=route["venue"],
                        category="bus",
                        starts_at=departs.astimezone(ZoneInfo("UTC")),
                        arrives_at=(departs + timedelta(hours=route["hours"])).astimezone(
                            ZoneInfo("UTC")
                        ),
                        origin=route["origin"],
                        destination=route["destination"],
                        operator=route["operator"],
                        ticket_price=Decimal(stable_number(external_id, low, high)),
                        seats=route["seats"],
                    )
                )
        return drafts
