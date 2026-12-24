"""Mesaj panosu şemaları (API sözleşmesi: Message, MessageCreate, MessageList; FR-30 – FR-32)."""

import uuid
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import CamelModel, IstanbulDateTime
from app.schemas.listing import UserSummary

BODY_MAX = 1000


class MessageCreate(CamelModel):
    body: str = Field(min_length=1, max_length=BODY_MAX)

    @field_validator("body", mode="before")
    @classmethod
    def strip_body(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class MessageOut(CamelModel):
    id: uuid.UUID
    # Silinmiş kullanıcının mesajında null (FR-06).
    author: UserSummary | None
    # Bakan kullanıcıdan gizliyse (incelemede veya kaldırılmış) null.
    body: str | None
    moderation_status: Literal["visible", "under_review", "removed"]
    # Silinen mesaj yalnızca `changedSince` yanıtında döner (gövdesi null).
    deleted: bool = False
    created_at: IstanbulDateTime
    updated_at: IstanbulDateTime
    # #164: çağıran kullanıcı bu mesajı şu an silebilir mi; silebiliyorsa ne zamana kadar
    # (bu an hariç). Süresiz silebiliyorsa (organizatör, ayara göre) veya silemiyorsa null.
    can_delete: bool = False
    deletable_until: IstanbulDateTime | None = None


class MessageList(CamelModel):
    items: list[MessageOut]
    next_cursor: uuid.UUID | None
    # Bir sonraki `changedSince` yoklamasında kullanılacak sunucu zamanı.
    synced_at: IstanbulDateTime
