"""Import listings from an outside source. Usage: python -m app.imports <source>

Sources: bus_sample. Outside data is fetched only here, never while serving a request.
"""

import sys

from sqlalchemy.orm import sessionmaker

from app.core.db import get_engine
from app.imports.bus_sample import BusSampleSource
from app.imports.repository import ImportRepository
from app.imports.service import ImportService
from app.imports.sources import CatalogSource

SOURCES = {"bus_sample": BusSampleSource}


def build_source(name: str) -> CatalogSource:
    if name not in SOURCES:
        raise SystemExit(f"Unknown source '{name}'. Choose from: {', '.join(sorted(SOURCES))}")
    return SOURCES[name]()


def main(argv: list[str]) -> None:
    if len(argv) != 1:
        raise SystemExit(__doc__)
    source = build_source(argv[0])
    with sessionmaker(bind=get_engine())() as session:
        report = ImportService(ImportRepository(session)).run(source)
        session.commit()
    print(report)


if __name__ == "__main__":
    main(sys.argv[1:])
