"""Öneriler (WBS-12.1, #35; FR-39, FR-40, UC-16)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core import clock
from app.core.database import get_db
from app.models.user import User
from app.schemas.recommendation import Recommendations
from app.services import recommendations as service

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("", response_model=Recommendations)
def get_recommendations(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Recommendations:
    """En fazla 10 yaklaşan ilan, ilgi alanlarına ve onaylı katılımlara benzerliğe göre (FR-39).
    Hiç katılımı olmayan kullanıcıya yalnızca ilgi alanlarından (`basis: interests`, FR-40).
    İlgi alanı ya da uygun ilan yoksa boş liste (UC-16 E1, E2)."""
    return service.recommend_for(db, user, clock.now())
