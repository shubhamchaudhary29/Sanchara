"""What every import source produces, and the shape a source must have."""

import hashlib
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class ListingDraft:
    """One listing as an outside source describes it, before it becomes an Event row."""

    external_id: str
    name: str
    venue: str
    category: str
    starts_at: datetime
    ticket_price: Decimal
    seats: int
    origin: str | None = None
    destination: str | None = None
    arrives_at: datetime | None = None
    operator: str | None = None


class CatalogSource(Protocol):
    name: str

    def fetch(self) -> list[ListingDraft]: ...


class SourceError(Exception):
    """An outside source refused or failed a request."""


class SourceNotConfigured(SourceError):
    """A source needs a key, token or file that isn't set."""


def stable_number(key: str, low: int, high: int) -> int:
    """A number in [low, high] that is always the same for the same key (for generated fields)."""
    digest = int(hashlib.sha256(key.encode()).hexdigest()[:12], 16)
    return low + digest % (high - low + 1)
