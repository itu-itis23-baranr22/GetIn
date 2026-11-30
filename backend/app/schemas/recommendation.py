"""Öneri yanıtı (API sözleşmesi: Recommendations; FR-39, FR-40)."""

from typing import Literal

from pydantic import Field

from app.recommendations import MAX_RECOMMENDATIONS
from app.schemas.common import CamelModel
from app.schemas.listing import ListingSummary


class Recommendations(CamelModel):
    # `interests`: kullanıcının onaylı katılımı yok, yalnızca ilgi alanları kullanıldı (FR-40).
    basis: Literal["interests", "interests_and_history"]
    # İlgi alanı yoksa (UC-16 E1) ya da uygun ilan yoksa (E2) boş liste; istemci E1'i kullanıcının
    # profilindeki boş ilgi alanı listesinden anlar (PO kararı).
    items: list[ListingSummary] = Field(max_length=MAX_RECOMMENDATIONS)
