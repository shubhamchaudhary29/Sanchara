"""The payment gateway for this process, or None when payments are off."""

from functools import lru_cache

from app.core.config import get_settings
from app.core.errors import ServiceUnavailableError
from app.payments.gateway import PaymentGateway
from app.payments.razorpay import RazorpayGateway


@lru_cache
def _razorpay(key_id: str, key_secret: str) -> RazorpayGateway:
    return RazorpayGateway(key_id=key_id, key_secret=key_secret)


def get_gateway() -> PaymentGateway | None:
    settings = get_settings()
    if settings.payments_provider == "none":
        return None
    if not (settings.razorpay_key_id and settings.razorpay_key_secret):
        raise ServiceUnavailableError(
            "Payments are switched on but RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET aren't set.",
            code="PAYMENT_UNAVAILABLE",
        )
    return _razorpay(settings.razorpay_key_id, settings.razorpay_key_secret)
