"""Admins verify, reject, suspend and reinstate vendors. Only the allowed moves work."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def review(client: TestClient, headers: dict, vendor, action: str, reason: str | None = None):
    body = {"reason": reason} if reason is not None else {}
    return client.post(f"/api/admin/vendors/{vendor.id}/{action}", json=body, headers=headers)


def test_verifying_records_who_reviewed_and_when(
    client: TestClient, admin_headers: dict, make_vendor, db_session: Session, make_user
) -> None:
    vendor, _ = make_vendor("pending")

    response = review(client, admin_headers, vendor, "verify")

    assert response.status_code == 200
    assert response.json()["status"] == "verified"
    db_session.refresh(vendor)
    assert vendor.reviewed_by is not None
    assert vendor.reviewed_at is not None


def test_rejecting_needs_a_reason_and_keeps_it(
    client: TestClient, admin_headers: dict, make_vendor
) -> None:
    vendor, _ = make_vendor("pending")

    assert review(client, admin_headers, vendor, "reject").status_code == 422
    response = review(client, admin_headers, vendor, "reject", "We couldn't reach this number")

    assert response.status_code == 200
    assert (response.json()["status"], response.json()["status_reason"]) == (
        "rejected",
        "We couldn't reach this number",
    )


def test_suspending_needs_a_reason_and_reinstating_clears_it(
    client: TestClient, admin_headers: dict, make_vendor
) -> None:
    vendor, _ = make_vendor("verified")

    assert review(client, admin_headers, vendor, "suspend", "").status_code == 422
    suspended = review(client, admin_headers, vendor, "suspend", "Complaints about cancelled buses")
    reinstated = review(client, admin_headers, vendor, "reinstate")

    assert suspended.json()["status"] == "suspended"
    assert (reinstated.json()["status"], reinstated.json()["status_reason"]) == ("verified", None)


@pytest.mark.parametrize(
    ("status", "action"),
    [
        ("rejected", "verify"),
        ("verified", "verify"),
        ("pending", "suspend"),
        ("verified", "reinstate"),
        ("suspended", "reject"),
    ],
)
def test_a_move_the_status_doesnt_allow_returns_409(
    client: TestClient, admin_headers: dict, make_vendor, status: str, action: str
) -> None:
    vendor, _ = make_vendor(status)

    response = review(client, admin_headers, vendor, action, "A reason")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_VENDOR_TRANSITION"


def test_an_unknown_vendor_returns_404(client: TestClient, admin_headers: dict) -> None:
    response = client.post(
        "/api/admin/vendors/00000000-0000-0000-0000-000000000000/verify",
        json={},
        headers=admin_headers,
    )

    assert response.status_code == 404


def test_only_admins_review_vendors(client: TestClient, make_vendor) -> None:
    vendor, vendor_headers = make_vendor("pending")

    assert review(client, vendor_headers, vendor, "verify").status_code == 403
    assert client.get("/api/admin/vendors", headers=vendor_headers).status_code == 403


def test_admins_list_applications_by_status_with_contact_details(
    client: TestClient, admin_headers: dict, make_vendor
) -> None:
    make_vendor("pending", name="Waiting Co")
    make_vendor("verified", name="Done Co")

    response = client.get("/api/admin/vendors?status=pending", headers=admin_headers)

    assert response.status_code == 200
    (only,) = response.json()["items"]
    assert only["business_name"] == "Waiting Co"
    assert only["user_email"].endswith("@example.com")
