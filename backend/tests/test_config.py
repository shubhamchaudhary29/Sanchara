import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_settings_refuse_to_load_without_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)

    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None)


def test_settings_read_values_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "s3cret")
    monkeypatch.setenv("JWT_TTL_MINUTES", "15")

    settings = Settings(_env_file=None)

    assert settings.jwt_secret == "s3cret"
    assert settings.jwt_ttl_minutes == 15
