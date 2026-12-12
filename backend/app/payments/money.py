"""Rupees to paise. Razorpay works in whole paise; the app keeps rupees as Decimal."""

from decimal import Decimal


def to_paise(rupees: Decimal) -> int:
    paise = rupees * 100
    if paise != paise.to_integral_value():
        raise ValueError(f"{rupees} rupees is not a whole number of paise")
    return int(paise)
