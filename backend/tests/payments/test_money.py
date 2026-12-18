"""Rupees to paise: Razorpay only takes whole paise."""

from decimal import Decimal

import pytest

from app.payments.money import to_paise


@pytest.mark.parametrize(
    ("rupees", "paise"),
    [("499.50", 49950), ("1", 100), ("0", 0), ("125000.05", 12500005)],
)
def test_rupees_become_whole_paise(rupees: str, paise: int) -> None:
    assert to_paise(Decimal(rupees)) == paise


def test_a_fraction_of_a_paisa_is_refused_not_rounded() -> None:
    with pytest.raises(ValueError, match="paise"):
        to_paise(Decimal("10.005"))
