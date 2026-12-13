"""Small helpers every service shares: the clock and the page-size cap."""

from datetime import UTC, datetime

MAX_PAGE_SIZE = 100


def utc_now() -> datetime:
    """Timezone-aware now. Services take it as a default so tests can pass a fake clock."""
    return datetime.now(UTC)


def cap_page_size(limit: int) -> int:
    """Clients may ask for any page size; we never return more than MAX_PAGE_SIZE rows."""
    return min(limit, MAX_PAGE_SIZE)
