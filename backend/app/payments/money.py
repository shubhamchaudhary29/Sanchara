"""Rupees to paise. Razorpay works in whole paise; the app keeps rupees as Decimal."""

from decimal import Decimal


def to_paise(rupees: Decimal) -> int:
    return int(rupees * 100)
