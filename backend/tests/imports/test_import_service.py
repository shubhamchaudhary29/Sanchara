"""ImportService: upsert listings from an outside source by (source, external_id)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bookings.models import Booking
from app.events.models import Event
from app.imports.repository import ImportRepository
from app.imports.service import ImportService
from app.imports.sources import ListingDraft

DEPARTS = datetime.now(UTC).replace(microsecond=0) + timedelta(days=3)


def draft(external_id: str, **overrides) -> ListingDraft:
    values = {
        "external_id": external_id,
        "name": f"Bus {external_id}",
        "venue": "Kashmere Gate ISBT",
        "category": "bus",
        "starts_at": DEPARTS,
        "arrives_at": DEPARTS + timedelta(hours=6),
        "origin": "Delhi",
        "destination": "Jaipur",
        "operator": "RSRTC",
        "ticket_price": Decimal("899.00"),
        "seats": 40,
    }
    values.update(overrides)
    return ListingDraft(**values)


class FakeSource:
    name = "bus_sample"

    def __init__(self, drafts: list[ListingDraft]) -> None:
        self.drafts = drafts

    def fetch(self) -> list[ListingDraft]:
        return self.drafts


def run(db: Session, drafts: list[ListingDraft]):
    return ImportService(ImportRepository(db)).run(FakeSource(drafts))


def imported(db: Session) -> list[Event]:
    return list(db.scalars(select(Event).where(Event.source == "bus_sample")))


def test_first_run_creates_every_listing(db_session: Session) -> None:
    report = run(db_session, [draft("a"), draft("b"), draft("c")])

    assert (report.created, report.updated, report.unchanged, report.skipped) == (3, 0, 0, 0)
    rows = imported(db_session)
    assert sorted(e.external_id for e in rows) == ["a", "b", "c"]
    assert all(e.seats_available == 40 and e.category == "bus" for e in rows)
    assert len({e.code for e in rows}) == 3


def test_a_rerun_creates_nothing_and_reports_everything_unchanged(db_session: Session) -> None:
    drafts = [draft("a"), draft("b")]
    run(db_session, drafts)

    report = run(db_session, drafts)

    assert (report.created, report.updated, report.unchanged, report.skipped) == (0, 0, 2, 0)
    assert len(imported(db_session)) == 2


def test_a_changed_listing_without_bookings_is_updated(db_session: Session) -> None:
    run(db_session, [draft("a")])

    report = run(db_session, [draft("a", ticket_price=Decimal("999.00"), operator="Zingbus")])

    assert report.updated == 1
    (bus,) = imported(db_session)
    assert bus.ticket_price == Decimal("999.00")
    assert bus.operator == "Zingbus"


def test_an_update_never_resets_seats(db_session: Session) -> None:
    run(db_session, [draft("a", seats=40)])
    (bus,) = imported(db_session)
    bus.seats_available = 12
    db_session.flush()

    run(db_session, [draft("a", seats=40, ticket_price=Decimal("950.00"))])

    db_session.refresh(bus)
    assert bus.seats_available == 12


def test_a_listing_with_bookings_keeps_its_price_time_and_route(
    db_session: Session, make_user
) -> None:
    run(db_session, [draft("a")])
    (bus,) = imported(db_session)
    user, _ = make_user()
    db_session.add(
        Booking(
            user_id=user.id,
            event_id=bus.id,
            tickets=1,
            unit_price=bus.ticket_price,
            total_price=bus.ticket_price,
        )
    )
    db_session.flush()

    changed = replace(
        draft("a"),
        ticket_price=Decimal("1500.00"),
        starts_at=DEPARTS + timedelta(hours=2),
        arrives_at=DEPARTS + timedelta(hours=8),
        destination="Ajmer",
    )
    report = run(db_session, [changed])

    assert report.skipped == 1
    db_session.refresh(bus)
    assert bus.ticket_price == Decimal("899.00")
    assert bus.starts_at == DEPARTS
    assert bus.destination == "Jaipur"


def test_manual_listings_are_never_touched(db_session: Session, make_event) -> None:
    manual = make_event(name="Admin's own bus", category="bus", seats=7)

    run(db_session, [draft("a")])

    db_session.refresh(manual)
    assert manual.name == "Admin's own bus"
    assert manual.seats_available == 7
    assert manual.source == "manual"
    total = db_session.scalar(select(func.count()).select_from(Event))
    assert total == 2
