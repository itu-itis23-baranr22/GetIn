"""Aktivite kategorileri (FR-04, FR-10). Liste sabittir ve migration ile eklenir."""

import uuid

from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

# Kategori kimlikleri anahtardan türetilir; böylece her veritabanında aynıdır ve istemci
# fixture'ları ile mock sunucu sabit id kullanabilir. Migration 0002 aynı formülü kullanır.
CATEGORY_NAMESPACE = uuid.UUID("6f1c2a8e-5d4b-4c3a-9e2f-1a0b9c8d7e6f")


def category_id_for(key: str) -> uuid.UUID:
    return uuid.uuid5(CATEGORY_NAMESPACE, key)


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Kodda kullanılan sabit anahtar (ör. "hiking"); öneri motoru da bunu kullanır (#35).
    key: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(String(200))
