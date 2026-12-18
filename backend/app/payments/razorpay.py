"""Razorpay over its REST API (test-mode keys work the same way as live ones)."""

import httpx

from app.payments.gateway import GatewayError, GatewayPayment, GatewayRefund
from app.payments.signatures import payment_signature_is_valid

API = "https://api.razorpay.com/v1"


class RazorpayGateway:
    def __init__(self, key_id: str, key_secret: str, http: httpx.Client | None = None) -> None:
        self.key_id = key_id
        self._secret = key_secret
        self.http = http or httpx.Client(timeout=15)

    def _call(self, method: str, path: str, json: dict | None = None) -> dict:
        try:
            response = self.http.request(
                method, f"{API}{path}", json=json, auth=(self.key_id, self._secret)
            )
        except httpx.HTTPError as exc:
            raise GatewayError(f"Couldn't reach Razorpay: {exc}") from exc
        if response.status_code >= 400:
            try:
                description = response.json()["error"]["description"]
            except (ValueError, KeyError, TypeError):
                description = response.text[:200]
            raise GatewayError(f"Razorpay answered {response.status_code}: {description}")
        return response.json()

    def create_order(self, *, amount_paise: int, receipt: str) -> str:
        order = self._call(
            "POST", "/orders", {"amount": amount_paise, "currency": "INR", "receipt": receipt}
        )
        return order["id"]

    def fetch_order_payments(self, order_id: str) -> list[GatewayPayment]:
        items = self._call("GET", f"/orders/{order_id}/payments")["items"]
        return [
            GatewayPayment(id=p["id"], status=p["status"], amount_paise=p["amount"]) for p in items
        ]

    def refund(self, *, payment_id: str, amount_paise: int) -> str:
        return self._call("POST", f"/payments/{payment_id}/refund", {"amount": amount_paise})["id"]

    def list_refunds(self, payment_id: str) -> list[GatewayRefund]:
        items = self._call("GET", f"/payments/{payment_id}/refunds")["items"]
        return [
            GatewayRefund(id=r["id"], amount_paise=r["amount"], status=r["status"]) for r in items
        ]

    def signature_is_valid(self, order_id: str, payment_id: str, signature: str) -> bool:
        return payment_signature_is_valid(order_id, payment_id, signature, self._secret)
