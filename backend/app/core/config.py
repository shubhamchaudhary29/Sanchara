"""Application settings, read from environment variables (or backend/.env)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/sanchara"
    jwt_secret: str = Field(alias="JWT_SECRET")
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
    # Of that, sign-up codes may use at most this many; the rest is kept for ticket emails.
    email_code_share: int = 300
    # Google sign-in: the OAuth client id from Google Cloud. Unset turns Google sign-in off.
    google_client_id: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
