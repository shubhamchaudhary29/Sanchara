"""RazorpayGateway, against responses in the shape of Razorpay's API. No network."""

import base64
import json

import httpx
import pytest

from app.payments.gateway import GatewayError, GatewayPayment, GatewayRefund
from app.payments.razorpay import RazorpayGateway


def gateway(handler) -> RazorpayGateway:
    return RazorpayGateway(
        key_id="rzp_test_key",
        key_secret="secret",
        http=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_create_order_sends_amount_in_paise_and_the_receipt() -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "id": "order_EKwxwAgItmmXdp",
                "entity": "order",
                "amount": 99900,
                "currency": "INR",
                "receipt": "b-1",
                "status": "created",
            },
        )

    order_id = gateway(handler).create_order(amount_paise=99900, receipt="b-1")

    assert order_id == "order_EKwxwAgItmmXdp"
    (request,) = seen
    assert request.method == "POST"
    assert str(request.url) == "https://api.razorpay.com/v1/orders"
    assert json.loads(request.content) == {"amount": 99900, "currency": "INR", "receipt": "b-1"}
    auth = base64.b64decode(request.headers["Authorization"].removeprefix("Basic ")).decode()
    assert auth == "rzp_test_key:secret"


def test_payments_of_an_order_are_listed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/orders/order_1/payments"
        return httpx.Response(
            200,
            json={
                "entity": "collection",
                "count": 2,
                "items": [
                    {"id": "pay_ok", "status": "captured", "amount": 99900, "order_id": "order_1"},
                    {"id": "pay_no", "status": "failed", "amount": 99900, "order_id": "order_1"},
                ],
            },
        )

    payments = gateway(handler).fetch_order_payments("order_1")

    assert payments == [
        GatewayPayment(id="pay_ok", status="captured", amount_paise=99900),
        GatewayPayment(id="pay_no", status="failed", amount_paise=99900),
    ]


def test_a_full_refund_is_requested_for_the_stored_amount() -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={"id": "rfnd_1", "entity": "refund", "amount": 99900, "status": "processed"},
        )

    refund_id = gateway(handler).refund(payment_id="pay_ok", amount_paise=99900)

    assert refund_id == "rfnd_1"
    assert seen[0].url.path == "/v1/payments/pay_ok/refund"
    assert json.loads(seen[0].content) == {"amount": 99900}


def test_existing_refunds_of_a_payment_are_listed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/payments/pay_ok/refunds"
        return httpx.Response(
            200,
            json={
                "entity": "collection",
                "count": 1,
                "items": [{"id": "rfnd_1", "amount": 99900, "status": "processed"}],
            },
        )

    assert gateway(handler).list_refunds("pay_ok") == [
        GatewayRefund(id="rfnd_1", amount_paise=99900, status="processed")
    ]


def test_a_razorpay_error_becomes_a_gateway_error_with_its_description() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={
                "error": {
                    "code": "BAD_REQUEST_ERROR",
                    "description": "The amount must be atleast INR 1.00",
                }
            },
        )

    with pytest.raises(GatewayError, match="The amount must be atleast INR 1.00"):
        gateway(handler).create_order(amount_paise=50, receipt="b-1")


def test_a_network_failure_becomes_a_gateway_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route to host")

    with pytest.raises(GatewayError, match="Razorpay"):
        gateway(handler).create_order(amount_paise=100, receipt="b-1")
