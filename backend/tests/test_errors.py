"""Every error response uses one envelope: {"error": {code, message, details, request_id}}."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.errors import ConflictError, NotFoundError
from app.main import create_app


class Item(BaseModel):
    quantity: int


def app_with_test_routes() -> FastAPI:
    app = create_app()

    @app.post("/_test/items")
    def create_item(item: Item) -> dict:
        return {"quantity": item.quantity}

    @app.get("/_test/conflict")
    def conflict() -> None:
        raise ConflictError("That event code is already in use.", code="EVENT_CODE_TAKEN")

    @app.get("/_test/missing")
    def missing() -> None:
        raise NotFoundError("Event not found.")

    @app.get("/_test/crash")
    def crash() -> None:
        raise RuntimeError("database password is hunter2")

    return app


def test_validation_error_has_the_standard_envelope() -> None:
    client = TestClient(app_with_test_routes())

    response = client.post("/_test/items", json={"quantity": "lots"})

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["message"]
    assert error["details"][0]["field"] == "quantity"
    assert error["request_id"]


def test_domain_conflict_maps_to_409_with_its_code() -> None:
    client = TestClient(app_with_test_routes())

    response = client.get("/_test/conflict")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_CODE_TAKEN"
    assert response.json()["error"]["message"] == "That event code is already in use."


def test_domain_not_found_maps_to_404() -> None:
    client = TestClient(app_with_test_routes())

    response = client.get("/_test/missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_unknown_route_returns_404_envelope() -> None:
    client = TestClient(app_with_test_routes())

    response = client.get("/no/such/route")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_unhandled_error_returns_500_without_leaking_details() -> None:
    client = TestClient(app_with_test_routes(), raise_server_exceptions=False)

    response = client.get("/_test/crash")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "hunter2" not in response.text
    assert "Traceback" not in response.text


def test_request_id_from_the_client_is_echoed_back() -> None:
    client = TestClient(app_with_test_routes())

    response = client.get("/_test/missing", headers={"X-Request-ID": "req-123"})

    assert response.headers["X-Request-ID"] == "req-123"
    assert response.json()["error"]["request_id"] == "req-123"
