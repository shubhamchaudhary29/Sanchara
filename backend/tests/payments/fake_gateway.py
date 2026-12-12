"""An in-memory stand-in for Razorpay, for tests. Signatures use the real HMAC check."""

import itertools
from collections.abc import Callable

from app.payments.gateway import GatewayError, GatewayPayment, GatewayRefund
from app.payments.signatures import payment_signature_is_valid

SECRET = "fake_secret"


class FakeGateway:
    key_id = "rzp_test_fake"

    def __init__(self) -> None:
        self._ids = itertools.count(1)
        self.orders: dict[str, dict] = {}  # order id -> {"amount", "receipt"}
        self.payments: dict[str, list[GatewayPayment]] = {}  # order id -> payments
        self.refunds: dict[str, list[GatewayRefund]] = {}  # payment id -> refunds
        self.fail_orders = False
        self.fail_refunds = False
        self.on_create_order: Callable[[str], None] | None = None
        self.fetched_orders: list[str] = []

    def create_order(self, *, amount_paise: int, receipt: str) -> str:
        if self.on_create_order:
            self.on_create_order(receipt)
        if self.fail_orders:
            raise GatewayError("Couldn't reach Razorpay: timed out")
        order_id = f"order_{next(self._ids)}"
        self.orders[order_id] = {"amount": amount_paise, "receipt": receipt}
        return order_id

    def pay(self, order_id: str, status: str = "captured") -> tuple[str, str]:
        """Simulate the customer paying in checkout. Returns (payment id, signature)."""
        import hashlib
        import hmac

        payment_id = f"pay_{next(self._ids)}"
        amount = self.orders[order_id]["amount"]
        self.payments.setdefault(order_id, []).append(GatewayPayment(payment_id, status, amount))
        signature = hmac.new(
            SECRET.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256
        ).hexdigest()
        return payment_id, signature

    def fetch_order_payments(self, order_id: str) -> list[GatewayPayment]:
        self.fetched_orders.append(order_id)
        return list(self.payments.get(order_id, []))

    def refund(self, *, payment_id: str, amount_paise: int) -> str:
        if self.fail_refunds:
            raise GatewayError("Couldn't reach Razorpay: timed out")
        if any(r.status != "failed" for r in self.refunds.get(payment_id, [])):
            raise GatewayError("Razorpay answered 400: The payment has been fully refunded already")
        refund_id = f"rfnd_{next(self._ids)}"
        self.refunds.setdefault(payment_id, []).append(
            GatewayRefund(refund_id, amount_paise, "processed")
        )
        return refund_id

    def list_refunds(self, payment_id: str) -> list[GatewayRefund]:
        return list(self.refunds.get(payment_id, []))

    def signature_is_valid(self, order_id: str, payment_id: str, signature: str) -> bool:
        return payment_signature_is_valid(order_id, payment_id, signature, SECRET)
