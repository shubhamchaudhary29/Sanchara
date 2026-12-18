"""Application settings, read from environment variables (or backend/.env)."""

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_LENGTH = 32
EXAMPLE_SECRETS = {"change-me-to-a-long-random-string"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/sanchara",
        validation_alias=AliasChoices("DATABASE_URL", "POSTGRES_URL"),
    )
    jwt_secret: str = Field(alias="JWT_SECRET")

    @field_validator("jwt_secret")
    @classmethod
    def _strong_secret(cls, value: str) -> str:
        # Whoever knows this can sign a token for any user, so refuse anything guessable.
        if len(value) < MIN_SECRET_LENGTH or value in EXAMPLE_SECRETS:
            raise ValueError(
                f"JWT_SECRET must be at least {MIN_SECRET_LENGTH} random characters and not "
                "the example value. Make one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        return value

    jwt_ttl_minutes: int = 7 * 24 * 60  # a login lasts 7 days
    # Comma-separated list of browser origins allowed to call the API.
    cors_origins: str = "http://localhost:5173"
    # Payments: "none" confirms bookings at once (v1 behaviour); "razorpay" takes payment first.
    payments_provider: Literal["none", "razorpay"] = "none"
    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    # Imports (python -m app.imports <source>). Each is needed only by its own source.
    tmdb_api_key: str | None = None
    trains_csv: str | None = None
    trains_limit: int = 200
    duffel_token: str | None = None
    # Email: "console" logs mail (dev); "smtp" sends through Gmail with an app password.
    email_provider: Literal["console", "smtp"] = "console"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    email_from: str | None = None
    email_daily_cap: int = 400
    # Interactive API docs at /docs and the schema at /openapi.json. Turn off in production.
    expose_docs: bool = False
    # Of that, sign-up codes may use at most this many; the rest is kept for ticket emails.
    email_code_share: int = 300
    # Google sign-in: the OAuth client id from Google Cloud. Unset turns Google sign-in off.
    google_client_id: str | None = None

    @field_validator("database_url")
    @classmethod
    def _use_psycopg3(cls, url: str) -> str:
        # Hosted Postgres (Neon, Vercel) hands out postgres:// URLs; SQLAlchemy needs the driver.
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix) :]
        return url

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
