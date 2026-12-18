"""Checking that a payment really came from Razorpay."""

import hashlib
import hmac


def payment_signature_is_valid(order_id: str, payment_id: str, signature: str, secret: str) -> bool:
    """Razorpay signs "order_id|payment_id" with the key secret. Pass the order id WE stored,
    never one from the browser, and compare in constant time."""
    expected = hmac.new(
        secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256
    ).hexdigest()
    # Bytes, so a signature with non-ASCII characters is simply wrong rather than an error.
    return hmac.compare_digest(expected.encode(), (signature or "").encode())
