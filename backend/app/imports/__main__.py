"""Import listings from an outside source. Usage: python -m app.imports <source>

Sources: bus_sample, tmdb, trains_csv, duffel.
Outside data is fetched only here, never while serving a request.
"""

import sys

from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.db import get_engine
from app.imports.bus_sample import BusSampleSource
from app.imports.duffel import DuffelSource
from app.imports.repository import ImportRepository
from app.imports.service import ImportService
from app.imports.sources import CatalogSource, SourceError
from app.imports.tmdb import TmdbSource
from app.imports.trains_csv import TrainsCsvSource

SOURCES = {
    "bus_sample": BusSampleSource,
    "duffel": lambda: DuffelSource(token=get_settings().duffel_token),
    "tmdb": lambda: TmdbSource(api_key=get_settings().tmdb_api_key),
    "trains_csv": lambda: TrainsCsvSource(
        path=get_settings().trains_csv, limit=get_settings().trains_limit
    ),
}


def build_source(name: str) -> CatalogSource:
    if name not in SOURCES:
        raise SystemExit(f"Unknown source '{name}'. Choose from: {', '.join(sorted(SOURCES))}")
    return SOURCES[name]()


def main(argv: list[str]) -> None:
    if len(argv) != 1:
        raise SystemExit(__doc__)
    source = build_source(argv[0])
    with sessionmaker(bind=get_engine())() as session:
        try:
            report = ImportService(ImportRepository(session)).run(source)
        except SourceError as exc:
            raise SystemExit(f"{argv[0]}: {exc}") from exc
        session.commit()
    print(report)
    if getattr(source, "bad_rows", 0):
        print(f"{source.bad_rows} rows in the file couldn't be read and were skipped")


if __name__ == "__main__":
    main(sys.argv[1:])
