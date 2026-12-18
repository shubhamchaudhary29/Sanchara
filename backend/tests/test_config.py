import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_settings_refuse_to_load_without_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)

    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None)


def test_settings_read_values_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "a" * 40)
    monkeypatch.setenv("JWT_TTL_MINUTES", "15")

    settings = Settings(_env_file=None)

    assert settings.jwt_secret == "a" * 40
    assert settings.jwt_ttl_minutes == 15


@pytest.mark.parametrize(
    "secret",
    ["short-secret", "change-me-to-a-long-random-string", "x" * 31],
)
def test_settings_refuse_a_weak_or_example_jwt_secret(
    monkeypatch: pytest.MonkeyPatch, secret: str
) -> None:
    """Anyone who knows the secret can sign a token for any user, so it must be long and unique."""
    monkeypatch.setenv("JWT_SECRET", secret)

    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None)


def test_sign_up_codes_use_their_own_key() -> None:
    """Codes are keyed with a key derived from the JWT secret, never the secret itself."""
    import hashlib
    import hmac

    from app.auth.service import code_key, hash_code

    secret = "b" * 40
    plain = hmac.new(secret.encode(), b"a@b.com:123456", hashlib.sha256).hexdigest()

    assert code_key(secret) != secret.encode()
    assert hash_code(secret, "a@b.com", "123456") != plain


@pytest.mark.parametrize("password", ["change-me-admin", "short1", "elevenchars"])
def test_seed_admin_refuses_a_weak_or_example_password(password: str) -> None:
    from app.seed_admin import check_admin_password

    with pytest.raises(SystemExit):
        check_admin_password(password)


def test_seed_admin_accepts_a_strong_password() -> None:
    from app.seed_admin import check_admin_password

    check_admin_password("a-strong-admin-password")
