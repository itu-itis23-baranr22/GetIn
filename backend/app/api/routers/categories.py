"""Kategori listesi: ilgi alanları, ilan formu ve filtreler bu listeyi kullanır (FR-04)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories import categories
from app.schemas.category import Category, CategoryList

router = APIRouter(prefix="/categories", tags=["reference"])


@router.get("", response_model=CategoryList)
def list_categories(db: Session = Depends(get_db)) -> CategoryList:
    """Giriş gerektirmez; kategoriler ada göre sıralıdır."""
    return CategoryList(items=[Category.from_category(c) for c in categories.list_all(db)])
