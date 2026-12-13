"""Seat labels come from the category's column scheme; rows grow with capacity."""

from app.events.seating import labels, lowest_free


def test_movie_seats_are_rows_of_twelve_lettered_a_onwards() -> None:
    assert labels("movie", 15) == [f"A{n}" for n in range(1, 13)] + ["B1", "B2", "B3"]


def test_movie_rows_go_past_z() -> None:
    assert labels("movie", 12 * 27)[-1] == "AA12"


def test_flight_seats_are_row_number_then_a_to_f() -> None:
    assert labels("flight", 8) == ["1A", "1B", "1C", "1D", "1E", "1F", "2A", "2B"]


def test_bus_and_train_seats_are_numbered() -> None:
    assert labels("bus", 4) == ["1", "2", "3", "4"]
    assert labels("train", 3) == ["1", "2", "3"]


def test_lowest_free_skips_taken_seats_in_order() -> None:
    assert lowest_free("movie", 12, taken={"A1", "A3"}, count=3) == ["A2", "A4", "A5"]


def test_lowest_free_returns_none_when_there_arent_enough() -> None:
    assert lowest_free("bus", 3, taken={"1", "2"}, count=2) is None
