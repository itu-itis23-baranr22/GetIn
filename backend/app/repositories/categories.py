"""Kategori sorguları."""

import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category


def list_all(db: Session) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.name)))


def get_by_ids(db: Session, ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, Category]:
    """`ids` içinden veritabanında bulunan kategoriler; bulunmayanlar sonuçta yoktur."""
    wanted = set(ids)
    if not wanted:
        return {}
    return {
        category.id: category
        for category in db.scalars(select(Category).where(Category.id.in_(wanted)))
    }
