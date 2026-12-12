"""python -m app.imports <source>"""

import pytest

from app.imports.__main__ import build_source


def test_an_unknown_source_is_a_clear_error() -> None:
    with pytest.raises(SystemExit, match="Unknown source 'ferries'"):
        build_source("ferries")


def test_the_bus_sample_needs_no_configuration() -> None:
    assert build_source("bus_sample").name == "bus_sample"
