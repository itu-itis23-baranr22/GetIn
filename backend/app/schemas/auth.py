"""Kayıt ve giriş şemaları (FR-01, FR-02, FR-58, NFR-19)."""

from typing import Literal

from pydantic import EmailStr, Field, field_validator

from app.core.security import MAX_PASSWORD_BYTES
from app.schemas.common import CamelModel, IstanbulDateTime
from app.schemas.user import CurrentUser

MIN_PASSWORD_LENGTH = 8


def normalize_email(value: str) -> str:
    """E-posta adresleri her yerde boşluksuz ve küçük harfle karşılaştırılır (FR-01)."""
    return value.strip().lower()


def check_password_rules(value: str) -> str:
    """Kayıt ve şifre sıfırlamada aynı kurallar (NFR-01; bcrypt en fazla 72 byte)."""
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must have at least {MIN_PASSWORD_LENGTH} characters.")
    if len(value.encode()) > MAX_PASSWORD_BYTES:
        raise ValueError(
            f"Password must be at most {MAX_PASSWORD_BYTES} bytes long. Letters such as "
            "ş, ğ or ü count as 2 bytes, so choose a shorter password."
        )
    return value


class RegisterRequest(CamelModel):
    name: str = Field(min_length=1, max_length=60)
    email: EmailStr
    password: str
    # Eksik gönderilirse de kendi mesajımız dönsün diye varsayılan False ve doğrulanır.
    is_adult: bool = Field(default=False, validate_default=True)
    privacy_notice_accepted: bool = Field(default=False, validate_default=True)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return check_password_rules(value)

    @field_validator("is_adult")
    @classmethod
    def check_adult(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("GetIn is only for adults. You must be at least 18 years old.")
        return value

    @field_validator("privacy_notice_accepted")
    @classmethod
    def check_privacy_notice(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("You must read and accept the privacy notice to create an account.")
        return value


class LoginRequest(CamelModel):
    # EmailStr değil: geçersiz biçimli adres de "yanlış e-posta veya şifre" almalı.
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return normalize_email(value)


class TokenResponse(CamelModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: IstanbulDateTime
    user: CurrentUser


class PasswordResetRequest(CamelModel):
    # EmailStr değil: geçersiz biçimli adres de 202 almalı, adres var mı belli olmamalı.
    email: str = Field(min_length=1, max_length=254)

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return normalize_email(value)


class PasswordResetConfirm(CamelModel):
    token: str = Field(min_length=1, max_length=200)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return check_password_rules(value)
