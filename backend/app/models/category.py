"""Etkinlik kategorileri (FR-04): ilgi alanları ve ilanlar bu listeden seçilir.

Liste migration 0002'de app/recommendations/default_categories.py'den yüklenir.
"""

import uuid

from sqlalchemy import String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

# Kategori kimliği slug'dan uuid5 ile türetilir; böylece her veritabanında (yerel, test, bulut)
# ve istemcilerde aynıdır. Bu değer değişirse kayıtlı tüm kimlikler değişir: değiştirmeyin.
CATEGORY_ID_NAMESPACE = uuid.UUID("615ff77a-20af-4fe0-b8e6-d6231c1fa382")


def category_id(slug: str) -> uuid.UUID:
    return uuid.uuid5(CATEGORY_ID_NAMESPACE, slug)


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("slug", name="uq_categories_slug"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    # default_categories.py'deki kimlik ("hiking"); API'de görünmez.
    slug: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(String(300))
