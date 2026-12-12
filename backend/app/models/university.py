"""Tanınan üniversiteler ve e-posta alan adları (FR-07, FR-09, FR-52)."""

import uuid

from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

# Migration 0003 İTÜ'yü bu ad alanıyla türetilen sabit id ile ekler.
UNIVERSITY_NAMESPACE = uuid.UUID("0d4f6a2c-8b1e-4f3a-a5c7-2e9d1b6f8a40")


def university_id_for(key: str) -> uuid.UUID:
    return uuid.uuid5(UNIVERSITY_NAMESPACE, key)


class University(Base):
    __tablename__ = "universities"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), unique=True)

    domains: Mapped[list["UniversityDomain"]] = relationship(
        back_populates="university", lazy="selectin", order_by="UniversityDomain.domain"
    )


class UniversityDomain(Base):
    """Doğrulamada kabul edilen alan adı (ör. itu.edu.tr). Moderatörler yönetir (FR-52)."""

    __tablename__ = "university_domains"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Küçük harfle saklanır; alt alan adları da kabul edilir (ogr.itu.edu.tr).
    domain: Mapped[str] = mapped_column(String(253), unique=True)
    university_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "universities.id", ondelete="CASCADE", name="fk_university_domains_university_id"
        ),
    )

    university: Mapped[University] = relationship(back_populates="domains", lazy="joined")
