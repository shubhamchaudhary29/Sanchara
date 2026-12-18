"""Fixed-window rate limits, counted in Postgres with one atomic upsert per hit."""

import math
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import TooManyRequestsError

KEEP_FOR = timedelta(days=1)


class TooManyAttemptsError(TooManyRequestsError):
    code = "TOO_MANY_ATTEMPTS"


def _window_start(now: datetime, window: timedelta) -> datetime:
    size = window.total_seconds()
    return datetime.fromtimestamp(math.floor(now.timestamp() / size) * size, UTC)


class RateLimitRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def hit(self, key: str, *, limit: int, window: timedelta, now: datetime) -> int | None:
        """Count one hit. None if it's within `limit`, else the seconds until the window ends.
        Counting first (rather than checking first) means parallel requests can't slip past."""
        start = _window_start(now, window)
        hits = self.session.execute(
            text(
                "INSERT INTO rate_limits (key, window_start, hits) VALUES (:k, :s, 1) "
                "ON CONFLICT (key, window_start) DO UPDATE SET hits = rate_limits.hits + 1 "
                "RETURNING hits"
            ),
            {"k": key, "s": start},
        ).scalar_one()
        if hits <= limit:
            return None
        return max(1, math.ceil((start + window - now).total_seconds()))

    def undo(self, key: str, *, window: timedelta, now: datetime) -> None:
        """Take back one hit (a successful login shouldn't count as a failure)."""
        self.session.execute(
            text(
                "UPDATE rate_limits SET hits = hits - 1 "
                "WHERE key = :k AND window_start = :s AND hits > 0"
            ),
            {"k": key, "s": _window_start(now, window)},
        )


def forget_old_windows(session: Session, *, now: datetime) -> int:
    result = session.execute(
        text("DELETE FROM rate_limits WHERE window_start < :cutoff"), {"cutoff": now - KEEP_FOR}
    )
    return result.rowcount or 0


def enforce(
    session: Session, key: str, *, limit: int, window: timedelta, now: datetime | None = None
) -> None:
    """Count a hit and commit it straight away (so a later error can't roll it back);
    raise 429 when over the limit."""
    wait = RateLimitRepository(session).hit(
        key, limit=limit, window=window, now=now or datetime.now(UTC)
    )
    session.commit()
    if wait is not None:
        raise TooManyAttemptsError(
            f"Too many attempts. Please wait {math.ceil(wait / 60)} minutes and try again.",
            details={"retry_after": wait},
        )
