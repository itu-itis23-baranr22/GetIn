"""Sabit kategori listesi (FR-04, FR-10, FR-19): ilgi alanları, ilan formu ve filtreler."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories import listings as repo
from app.schemas.listing import CategoryList, CategoryOut

router = APIRouter(prefix="/categories", tags=["reference"])


@router.get("", response_model=CategoryList)
def list_categories(db: Session = Depends(get_db)) -> CategoryList:
    return CategoryList(
        items=[
            CategoryOut(id=c.id, name=c.name, description=c.description)
            for c in repo.list_categories(db)
        ]
    )
