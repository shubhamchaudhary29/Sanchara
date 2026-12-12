"""What the app needs from a payment provider. Razorpay implements it; tests use a fake."""

from dataclasses import dataclass
from typing import Protocol


class GatewayError(Exception):
    """The provider refused a request or couldn't be reached."""


@dataclass(frozen=True)
class GatewayPayment:
    id: str
    status: str  # "captured", "authorized", "failed", ...
    amount_paise: int


@dataclass(frozen=True)
class GatewayRefund:
    id: str
    amount_paise: int
    status: str


class PaymentGateway(Protocol):
    key_id: str

    def create_order(self, *, amount_paise: int, receipt: str) -> str: ...
    def fetch_order_payments(self, order_id: str) -> list[GatewayPayment]: ...
    def refund(self, *, payment_id: str, amount_paise: int) -> str: ...
    def list_refunds(self, payment_id: str) -> list[GatewayRefund]: ...
    def signature_is_valid(self, order_id: str, payment_id: str, signature: str) -> bool: ...
