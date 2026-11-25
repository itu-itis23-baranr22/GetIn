"""Okul e-postası doğrulama ve üniversite şemaları (FR-07, FR-08, FR-52)."""

import re
import uuid
from typing import Self

from pydantic import EmailStr, Field, field_validator, model_validator

from app.schemas.auth import normalize_email
from app.schemas.common import CamelModel, IstanbulDateTime
from app.schemas.user import VerifiedStudentBadge

DOMAIN_PATTERN = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,}$")


class StudentVerificationRequest(CamelModel):
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return normalize_email(value)


class TokenConfirmRequest(CamelModel):
    token: str = Field(min_length=1, max_length=200)


class StudentVerification(CamelModel):
    verified_student: VerifiedStudentBadge
    verified_at: IstanbulDateTime


class UniversityOut(CamelModel):
    id: uuid.UUID
    name: str
    domains: list[str]


class UniversityList(CamelModel):
    items: list[UniversityOut]


class UniversityRef(CamelModel):
    id: uuid.UUID
    name: str


class UniversityDomainOut(CamelModel):
    id: uuid.UUID
    domain: str
    university: UniversityRef


class UniversityDomainList(CamelModel):
    items: list[UniversityDomainOut]


class UniversityDomainCreate(CamelModel):
    """`universityId` (var olan üniversite) veya `universityName` (yeni üniversite) verilir.

    Sözleşmede yalnızca `universityId` var; yeni bir üniversitenin ilk alan adını
    eklemek için `universityName` eklendi (US-41-S1).
    """

    domain: str = Field(max_length=253)
    university_id: uuid.UUID | None = None
    university_name: str | None = Field(default=None, min_length=2, max_length=120)

    @field_validator("domain", mode="before")
    @classmethod
    def normalize_domain(cls, value: object) -> object:
        return value.strip().lower().removeprefix("@") if isinstance(value, str) else value

    @field_validator("domain")
    @classmethod
    def check_domain(cls, value: str) -> str:
        if not DOMAIN_PATTERN.match(value) or ".." in value:
            raise ValueError("Enter a domain such as boun.edu.tr.")
        return value

    @field_validator("university_name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def one_university(self) -> Self:
        if (self.university_id is None) == (self.university_name is None):
            raise ValueError("Send either universityId or universityName.")
        return self
