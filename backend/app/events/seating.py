"""Seat layouts. Each category has one column scheme; the number of rows grows with capacity.

| movie  | 12 across, rows A, B, … Z, AA, …  | C5   | the customer picks |
| bus    | 2 + 1 across, numbered            | 17   | the customer picks |
| train  | 8 per bay, numbered               | 23   | the server assigns |
| flight | A–F across, row number first      | 14A  | the server assigns |
"""

import math
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Scheme:
    columns: int
    aisles_after: tuple[int, ...]  # an aisle follows these column numbers
    customer_picks: bool


SCHEMES = {
    "movie": Scheme(columns=12, aisles_after=(6,), customer_picks=True),
    "bus": Scheme(columns=3, aisles_after=(2,), customer_picks=True),
    "train": Scheme(columns=8, aisles_after=(4,), customer_picks=False),
    "flight": Scheme(columns=6, aisles_after=(3,), customer_picks=False),
}


def _row_name(index: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA."""
    name = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


def label(category: str, row: int, col: int) -> str:
    """The label of the seat at (row, col), both counted from 0."""
    columns = SCHEMES[category].columns
    if category == "movie":
        return f"{_row_name(row)}{col + 1}"
    if category == "flight":
        return f"{row + 1}{'ABCDEF'[col]}"
    return str(row * columns + col + 1)


def positions(category: str, capacity: int) -> list[tuple[int, int, str]]:
    """(row, col, label) for every seat, in booking order."""
    columns = SCHEMES[category].columns
    rows = math.ceil(capacity / columns) if capacity else 0
    seats = [(r, c, label(category, r, c)) for r in range(rows) for c in range(columns)]
    return seats[:capacity]


def labels(category: str, capacity: int) -> list[str]:
    return [seat[2] for seat in positions(category, capacity)]


def lowest_free(
    category: str, capacity: int, *, taken: Iterable[str], count: int
) -> list[str] | None:
    """The first `count` free seats in order, or None if there aren't that many."""
    taken = set(taken)
    free = [s for s in labels(category, capacity) if s not in taken]
    return free[:count] if len(free) >= count else None
