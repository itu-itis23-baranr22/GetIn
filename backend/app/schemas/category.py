"""Kategori yanıt şemaları (API sözleşmesi: Category)."""

import uuid

from app.models.category import Category as CategoryModel
from app.schemas.common import CamelModel


class Category(CamelModel):
    id: uuid.UUID
    name: str
    description: str

    @classmethod
    def from_category(cls, category: CategoryModel) -> "Category":
        return cls(id=category.id, name=category.name, description=category.description)


class CategoryList(CamelModel):
    items: list[Category]
