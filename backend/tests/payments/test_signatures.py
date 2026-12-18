"""Razorpay payment signature: HMAC-SHA256 of "order_id|payment_id" with the key secret."""

from app.payments.signatures import payment_signature_is_valid

SECRET = "test_secret_123"
ORDER = "order_IluGWxBm9U8zJ8"
PAYMENT = "pay_IH4NVgf4Dreq1l"
# Worked out once with: hmac.new(SECRET, f"{ORDER}|{PAYMENT}", sha256).hexdigest()
SIGNATURE = "dd10dc6900b1b1b153e98a89d70d180893bd1e5b8810eb3e95e68f040adb9731"


def test_a_known_good_signature_passes() -> None:
    assert payment_signature_is_valid(ORDER, PAYMENT, SIGNATURE, SECRET)


def test_a_tampered_signature_fails() -> None:
    tampered = SIGNATURE[:-1] + ("0" if SIGNATURE[-1] != "0" else "1")

    assert not payment_signature_is_valid(ORDER, PAYMENT, tampered, SECRET)


def test_a_signature_for_another_order_fails() -> None:
    assert not payment_signature_is_valid("order_someoneElse", PAYMENT, SIGNATURE, SECRET)


def test_the_wrong_secret_fails() -> None:
    assert not payment_signature_is_valid(ORDER, PAYMENT, SIGNATURE, "another_secret")


def test_an_empty_signature_fails() -> None:
    assert not payment_signature_is_valid(ORDER, PAYMENT, "", SECRET)
