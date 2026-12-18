"""Movies from TMDB's now_playing list for India.

Real: title and TMDB id. Generated, because TMDB has no cinemas, showtimes or prices: two
cinemas per movie, SHOWTIMES_PER_DAY shows a day for the next 3 days, price and seats.
Generated values come from a hash of the TMDB id, so every run produces the same shows.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import httpx

from app.imports.sources import ListingDraft, SourceError, SourceNotConfigured, stable_number

IST = ZoneInfo("Asia/Kolkata")
UTC = ZoneInfo("UTC")
NOW_PLAYING = "https://api.themoviedb.org/3/movie/now_playing"
DAYS_AHEAD = 3

CINEMAS = [
    {"id": "pvr-citywalk", "name": "PVR Select Citywalk, Delhi"},
    {"id": "inox-nariman", "name": "INOX Nariman Point, Mumbai"},
    {"id": "pvr-orion", "name": "PVR Orion Mall, Bengaluru"},
    {"id": "cinepolis-sky", "name": "Cinépolis Seasons Mall, Pune"},
    {"id": "amb-gachibowli", "name": "AMB Cinemas, Hyderabad"},
    {"id": "sathyam", "name": "Sathyam Cinemas, Chennai"},
]
SHOWTIMES = ["10:15", "13:30", "16:45", "19:30", "22:30"]
SHOWTIMES_PER_DAY = 2


class TmdbSource:
    name = "tmdb"

    def __init__(
        self,
        api_key: str | None,
        today: date | None = None,
        http: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key
        self.today = today or datetime.now(IST).date()
        self.http = http or httpx.Client(timeout=10)

    def fetch(self) -> list[ListingDraft]:
        if not self.api_key:
            raise SourceNotConfigured(
                "Set TMDB_API_KEY (a free key from themoviedb.org, Settings > API) in backend/.env."
            )
        response = self.http.get(
            NOW_PLAYING, params={"api_key": self.api_key, "region": "IN", "page": 1}
        )
        if response.status_code != 200:
            message = response.json().get("status_message", "") if response.content else ""
            raise SourceError(f"TMDB answered {response.status_code}: {message}".rstrip(": "))
        return [draft for movie in response.json()["results"] for draft in self._shows(movie)]

    def _shows(self, movie: dict) -> list[ListingDraft]:
        movie_id = str(movie["id"])
        first = stable_number(movie_id, 0, len(CINEMAS) - 1)
        cinemas = [CINEMAS[first], CINEMAS[(first + 1) % len(CINEMAS)]]
        price = Decimal(stable_number(f"{movie_id}:price", 15, 45) * 10)
        drafts = []
        for cinema in cinemas:
            start = stable_number(
                f"{movie_id}:{cinema['id']}", 0, len(SHOWTIMES) - SHOWTIMES_PER_DAY
            )
            times = SHOWTIMES[start : start + SHOWTIMES_PER_DAY]
            for offset in range(1, DAYS_AHEAD + 1):
                day = self.today + timedelta(days=offset)
                for showtime in times:
                    hour, minute = (int(p) for p in showtime.split(":"))
                    starts = datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)
                    drafts.append(
                        ListingDraft(
                            external_id=f"{movie_id}:{cinema['id']}:{day.isoformat()}T{showtime}",
                            name=movie["title"][:200],
                            venue=cinema["name"],
                            category="movie",
                            starts_at=starts.astimezone(UTC),
                            ticket_price=price,
                            seats=120,
                        )
                    )
        return drafts
