"""Users: password hashing, case-insensitive unique emails, and the admin seed command."""

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.repository import UserRepository
from app.core.errors import ConflictError
from app.core.security import hash_password, verify_password
from app.seed_admin import seed_admin


def test_password_hash_verifies_and_is_not_the_plain_password() -> None:
    hashed = hash_password("correct horse")

    assert hashed != "correct horse"
    assert verify_password("correct horse", hashed)


def test_wrong_password_does_not_verify() -> None:
    assert not verify_password("wrong", hash_password("correct horse"))


def test_repository_stores_email_lowercase(db_session: Session) -> None:
    user = UserRepository(db_session).create(
        name="Asha", email="Asha@Example.com", password_hash=hash_password("secret123")
    )

    assert user.email == "asha@example.com"
    assert user.role == "user"


def test_email_is_unique_regardless_of_case(db_session: Session) -> None:
    repo = UserRepository(db_session)
    repo.create(name="Asha", email="asha@example.com", password_hash="x")

    with pytest.raises(ConflictError) as exc:
        repo.create(name="Other", email="ASHA@example.com", password_hash="y")

    assert exc.value.code == "EMAIL_TAKEN"


def test_database_rejects_duplicate_email_in_any_case(db_session: Session) -> None:
    insert = text(
        "INSERT INTO users (id, name, email, password_hash, role) "
        "VALUES (gen_random_uuid(), :name, :email, 'x', 'user')"
    )
    db_session.execute(insert, {"name": "A", "email": "dup@example.com"})

    with pytest.raises(IntegrityError):
        db_session.execute(insert, {"name": "B", "email": "DUP@example.com"})


def test_database_rejects_unknown_role(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO users (id, name, email, password_hash, role) "
                "VALUES (gen_random_uuid(), 'A', 'a@example.com', 'x', 'superuser')"
            )
        )


def test_seed_admin_creates_one_admin_and_is_safe_to_rerun(db_session: Session) -> None:
    seed_admin(db_session, email="Admin@Sanchara.dev", password="admin-pass", name="Admin")
    seed_admin(db_session, email="admin@sanchara.dev", password="admin-pass", name="Admin")

    admins = db_session.scalars(select(User).where(User.role == "admin")).all()
    assert len(admins) == 1
    assert admins[0].email == "admin@sanchara.dev"
    assert verify_password("admin-pass", admins[0].password_hash)
    assert db_session.scalar(select(func.count()).select_from(User)) == 1
