"""Flights from Duffel's test mode (DUFFEL_TOKEN, a duffel_test_ token).

Real: airports, departure and arrival times, flight numbers. The airline is Duffel Airways,
Duffel's fictional test airline, and is labelled as such. Generated: price in rupees and seats.
We only copy the schedule; nothing is ever booked through Duffel.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import httpx

from app.imports.sources import ListingDraft, SourceError, SourceNotConfigured, stable_number

UTC = ZoneInfo("UTC")
IST = ZoneInfo("Asia/Kolkata")
OFFER_REQUESTS = "https://api.duffel.com/air/offer_requests"
ROUTES = [("DEL", "BOM"), ("DEL", "BLR"), ("BOM", "GOI"), ("BLR", "HYD"), ("MAA", "DEL")]
DAYS_AHEAD = 3
TEST_AIRLINE = "Duffel Airways"


def _at(local: str, airport: dict) -> datetime:
    """Duffel gives local airport times without an offset; attach the airport's zone."""
    return datetime.fromisoformat(local).replace(tzinfo=ZoneInfo(airport["time_zone"]))


class DuffelSource:
    name = "duffel"

    def __init__(
        self,
        token: str | None,
        today: date | None = None,
        routes: list[tuple[str, str]] = ROUTES,
        days: int = DAYS_AHEAD,
        http: httpx.Client | None = None,
    ) -> None:
        self.token = token
        self.today = today or datetime.now(IST).date()
        self.routes = routes
        self.days = days
        self.http = http or httpx.Client(timeout=30)

    def fetch(self) -> list[ListingDraft]:
        if not self.token:
            raise SourceNotConfigured(
                "Set DUFFEL_TOKEN to a test-mode token (it starts with duffel_test_) from "
                "app.duffel.com, Developers > Access tokens, in backend/.env."
            )
        flights: dict[str, ListingDraft] = {}
        for origin, destination in self.routes:
            for offset in range(1, self.days + 1):
                day = self.today + timedelta(days=offset)
                for offer in self._offers(origin, destination, day):
                    draft = self._direct_flight(offer)
                    if draft:
                        # Many fares for one flight: keep a single listing.
                        flights.setdefault(draft.external_id, draft)
        return list(flights.values())

    def _offers(self, origin: str, destination: str, day: date) -> list[dict]:
        response = self.http.post(
            OFFER_REQUESTS,
            params={"return_offers": "true"},
            headers={
                "Authorization": f"Bearer {self.token}",
                "Duffel-Version": "v2",
                "Accept": "application/json",
            },
            json={
                "data": {
                    "slices": [
                        {
                            "origin": origin,
                            "destination": destination,
                            "departure_date": day.isoformat(),
                        }
                    ],
                    "passengers": [{"type": "adult"}],
                    "cabin_class": "economy",
                }
            },
        )
        if response.status_code not in (200, 201):
            errors = response.json().get("errors", []) if response.content else []
            message = errors[0].get("message", "") if errors else ""
            raise SourceError(f"Duffel answered {response.status_code}: {message}".rstrip(": "))
        return response.json()["data"].get("offers", [])

    @staticmethod
    def _direct_flight(offer: dict) -> ListingDraft | None:
        segments = offer["slices"][0]["segments"]
        if len(segments) != 1:
            return None  # connections are out of scope (no multi-segment trips)
        seg = segments[0]
        carrier = seg["marketing_carrier"]
        number = f"{carrier['iata_code']} {seg['marketing_carrier_flight_number']}"
        origin, destination = seg["origin"], seg["destination"]
        departs = _at(seg["departing_at"], origin)
        external_id = (
            f"{number.replace(' ', '')}:{departs.date().isoformat()}:"
            f"{origin['iata_code']}-{destination['iata_code']}"
        )
        operator = carrier["name"]
        if operator == TEST_AIRLINE:
            operator = f"{TEST_AIRLINE} (test airline)"
        return ListingDraft(
            external_id=external_id,
            name=f"{number} {origin['city_name']} to {destination['city_name']}"[:200],
            venue=f"{origin['name']} ({origin['iata_code']})"[:200],
            category="flight",
            starts_at=departs.astimezone(UTC),
            arrives_at=_at(seg["arriving_at"], destination).astimezone(UTC),
            origin=origin["city_name"][:120],
            destination=destination["city_name"][:120],
            operator=operator[:120],
            ticket_price=Decimal(stable_number(external_id, 25, 90) * 100),
            seats=stable_number(f"{external_id}:seats", 30, 180),
        )
