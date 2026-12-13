import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

MAX_PASSWORD_BYTES = 72  # bcrypt's limit


class RegisterRequest(BaseModel):
    # Unknown fields (such as "role") are ignored, never applied.
    model_config = ConfigDict(extra="ignore")

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def _fits_bcrypt(cls, value: str) -> str:
        # bcrypt reads at most 72 bytes; accented letters and emoji take 2 to 4 bytes each.
        if len(value.encode()) > MAX_PASSWORD_BYTES:
            raise ValueError(f"Use at most {MAX_PASSWORD_BYTES} bytes (fewer if it has accents).")
        return value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    role: str
    created_at: datetime | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CheckInboxOut(BaseModel):
    status: Literal["check_inbox"] = "check_inbox"


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    # The password chosen at sign-up: proves the person verifying is the one who set it.
    password: str = Field(min_length=1, max_length=128)


class ResendCodeRequest(BaseModel):
    email: EmailStr


class GoogleSignInRequest(BaseModel):
    credential: str = Field(min_length=1, max_length=4096)
