"""İlan, kategori ve üniversite sorguları."""

import uuid
from collections.abc import Iterable, Sequence
from datetime import datetime

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.listing import Listing, ListingStatus
from app.models.university import University


def get(db: Session, listing_id: uuid.UUID) -> Listing | None:
    return db.get(Listing, listing_id)


def search(
    db: Session,
    conditions: Sequence[ColumnElement[bool]],
    order_by: Sequence[ColumnElement],
    offset: int,
    limit: int,
) -> tuple[list[Listing], int]:
    """Koşullara uyan ilanların bir sayfası ve toplam sayısı."""
    total = db.scalar(select(func.count()).select_from(Listing).where(*conditions))
    if offset >= total:
        return [], total
    items = db.scalars(
        select(Listing).where(*conditions).order_by(*order_by).offset(offset).limit(limit)
    )
    return list(items), total


def count_created_since(db: Session, organizer_id: uuid.UUID, since: datetime) -> int:
    """Kullanıcının `since`'ten bu yana oluşturduğu ilan sayısı (iptal edilenler dahil)."""
    return db.scalar(
        select(func.count())
        .select_from(Listing)
        .where(Listing.organizer_id == organizer_id, Listing.created_at >= since)
    )


def upcoming_for_organizer(db: Session, organizer_id: uuid.UUID, now: datetime) -> list[Listing]:
    """Kullanıcının henüz başlamamış ve iptal/tamamlanmamış ilanları (taslaklar dahil)."""
    return list(
        db.scalars(
            select(Listing).where(
                Listing.organizer_id == organizer_id,
                Listing.start_time > now,
                Listing.status.not_in((ListingStatus.CANCELLED, ListingStatus.COMPLETED)),
            )
        )
    )


def get_category(db: Session, category_id: uuid.UUID) -> Category | None:
    return db.get(Category, category_id)


def list_categories(db: Session) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.name)))


def get_categories(db: Session, ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, Category]:
    """`ids` içinden veritabanında bulunan kategoriler; bulunmayanlar sonuçta yoktur (FR-04)."""
    wanted = set(ids)
    if not wanted:
        return {}
    return {
        category.id: category
        for category in db.scalars(select(Category).where(Category.id.in_(wanted)))
    }


def get_university(db: Session, university_id: uuid.UUID) -> University | None:
    return db.get(University, university_id)
