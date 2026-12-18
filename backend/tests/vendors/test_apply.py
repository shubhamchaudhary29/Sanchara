"""Applying to sell on Sanchara, and seeing where your application stands."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.vendors.models import Vendor

APPLICATION = {
    "business_name": "Shree Travels",
    "contact_phone": "+91 98100 12345",
    "categories": ["bus", "train"],
}


def apply(client: TestClient, headers: dict, **overrides):
    return client.post(
        "/api/vendor/application", json={**APPLICATION, **overrides}, headers=headers
    )


# The database


def insert(db: Session, user_id, *, categories="{bus}", status="pending") -> None:
    db.execute(
        text(
            "INSERT INTO vendors (id, user_id, business_name, contact_phone, categories, status) "
            "VALUES (gen_random_uuid(), :u, 'Biz', '9810012345', CAST(:c AS text[]), :s)"
        ),
        {"u": user_id, "c": categories, "s": status},
    )


def test_database_allows_one_vendor_per_user(db_session: Session, make_user) -> None:
    user, _ = make_user()
    insert(db_session, user.id)

    with pytest.raises(IntegrityError):
        insert(db_session, user.id)


@pytest.mark.parametrize("categories", ["{ship}", "{}", "{bus,ferry}"])
def test_database_rejects_categories_that_arent_ours(
    db_session: Session, make_user, categories: str
) -> None:
    user, _ = make_user()

    with pytest.raises(IntegrityError):
        insert(db_session, user.id, categories=categories)


def test_database_rejects_an_unknown_status(db_session: Session, make_user) -> None:
    user, _ = make_user()

    with pytest.raises(IntegrityError):
        insert(db_session, user.id, status="approved")


# The API


def test_a_user_applies_and_is_pending(client: TestClient, user_headers: dict) -> None:
    response = apply(client, user_headers)

    assert response.status_code == 201
    vendor = response.json()
    assert vendor["status"] == "pending"
    assert vendor["business_name"] == "Shree Travels"
    assert sorted(vendor["categories"]) == ["bus", "train"]
    assert vendor["status_reason"] is None


def test_applying_twice_returns_409(client: TestClient, user_headers: dict) -> None:
    apply(client, user_headers)

    response = apply(client, user_headers, business_name="Second try")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "VENDOR_EXISTS"


def test_an_admin_cant_apply(client: TestClient, admin_headers: dict) -> None:
    assert apply(client, admin_headers).status_code == 403


def test_applying_needs_login(client: TestClient) -> None:
    assert apply(client, {}).status_code == 401


@pytest.mark.parametrize(
    "bad",
    [{"categories": []}, {"categories": ["ship"]}, {"business_name": ""}, {"contact_phone": "12"}],
)
def test_an_incomplete_application_returns_422(
    client: TestClient, user_headers: dict, bad: dict
) -> None:
    assert apply(client, user_headers, **bad).status_code == 422


def test_a_rejected_vendor_can_apply_again_and_is_pending_once_more(
    client: TestClient, db_session: Session, make_user
) -> None:
    user, headers = make_user()
    apply(client, headers)
    db_session.execute(
        update(Vendor)
        .where(Vendor.user_id == user.id)
        .values(status="rejected", status_reason="Phone number didn't answer")
    )

    response = apply(client, headers, business_name="Shree Travels Pvt Ltd", categories=["bus"])

    assert response.status_code == 201
    vendor = response.json()
    assert (vendor["status"], vendor["status_reason"]) == ("pending", None)
    assert vendor["business_name"] == "Shree Travels Pvt Ltd"
    assert vendor["categories"] == ["bus"]


def test_my_vendor_status_is_404_until_i_apply(client: TestClient, user_headers: dict) -> None:
    assert client.get("/api/vendor/me", headers=user_headers).status_code == 404

    apply(client, user_headers)
    response = client.get("/api/vendor/me", headers=user_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "pending"
