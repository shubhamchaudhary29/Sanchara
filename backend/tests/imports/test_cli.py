"""python -m app.imports <source>"""

import pytest

from app.imports.__main__ import build_source


def test_an_unknown_source_is_a_clear_error() -> None:
    with pytest.raises(SystemExit, match="Unknown source 'ferries'"):
        build_source("ferries")


def test_the_bus_sample_needs_no_configuration() -> None:
    assert build_source("bus_sample").name == "bus_sample"


def test_tmdb_without_a_key_explains_what_to_set(monkeypatch) -> None:
    from app.core.config import get_settings
    from app.imports.__main__ import main

    monkeypatch.setattr(get_settings(), "tmdb_api_key", None, raising=False)

    with pytest.raises(SystemExit, match="TMDB_API_KEY"):
        main(["tmdb"])
