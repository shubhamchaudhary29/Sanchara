"""Upsert listings from an outside source. No SQL or HTTP in here."""

import hashlib
from dataclasses import dataclass

from app.events.models import Event
from app.imports.repository import ImportStore
from app.imports.sources import CatalogSource, ListingDraft

# Fields an import may change on an existing listing. Seats are never among them:
# after creation they move only through bookings, cancels and add-seats.
UPDATABLE = (
    "name",
    "venue",
    "starts_at",
    "arrives_at",
    "origin",
    "destination",
    "operator",
    "ticket_price",
)


@dataclass
class ImportReport:
    source: str
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    skipped: int = 0

    def __str__(self) -> str:
        return (
            f"{self.source}: {self.created} created, {self.updated} updated, "
            f"{self.unchanged} unchanged, {self.skipped} skipped (have bookings)"
        )


def listing_code(source: str, external_id: str) -> str:
    """A short unique event code for an imported listing, e.g. BUS-3f9a1c2b7d."""
    prefix = {"bus_sample": "BUS", "trains_csv": "TRN", "tmdb": "MOV", "duffel": "FLT"}
    digest = hashlib.sha256(f"{source}:{external_id}".encode()).hexdigest()[:10]
    return f"{prefix.get(source, 'IMP')}-{digest}"


class ImportService:
    def __init__(self, store: ImportStore) -> None:
        self.store = store

    def run(self, source: CatalogSource) -> ImportReport:
        drafts = source.fetch()
        report = ImportReport(source=source.name)
        existing = self.store.find(source.name, [d.external_id for d in drafts])
        for draft in drafts:
            event = existing.get(draft.external_id)
            if event is None:
                self.store.add(self._new_event(source.name, draft))
                report.created += 1
                continue
            changes = {
                f: getattr(draft, f) for f in UPDATABLE if getattr(event, f) != getattr(draft, f)
            }
            if not changes:
                report.unchanged += 1
            elif self.store.has_bookings(event.id):
                # People bought tickets at this price, time and route; keep them as sold.
                report.skipped += 1
            else:
                for field, value in changes.items():
                    setattr(event, field, value)
                report.updated += 1
        self.store.flush()
        return report

    @staticmethod
    def _new_event(source: str, draft: ListingDraft) -> Event:
        return Event(
            code=listing_code(source, draft.external_id),
            source=source,
            external_id=draft.external_id,
            category=draft.category,
            seats_available=draft.seats,
            **{f: getattr(draft, f) for f in UPDATABLE},
        )
