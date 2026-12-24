"""Şikayet ve moderasyon paneli şemaları (API sözleşmesi: ReportCreate, Report, QueueItem,
CaseDecision, SuspensionRequest, Suspension, Keyword, AuditEntry; FR-46 – FR-50, NFR-20)."""

import uuid
from typing import Literal, Self

from pydantic import AwareDatetime, Field, field_validator, model_validator

from app.schemas.common import CamelModel, IstanbulDateTime
from app.schemas.listing import UserSummary


def _strip(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class ReportCreate(CamelModel):
    target_type: Literal["listing", "message", "user"]
    target_id: uuid.UUID
    reason: Literal["spam", "harassment", "unsafe_behaviour", "fake_listing", "other"]
    comment: str | None = Field(default=None, max_length=500)

    _strip_comment = field_validator("comment", mode="before")(_strip)


class ReportOut(CamelModel):
    id: uuid.UUID
    status: Literal["open", "resolved"]
    created_at: IstanbulDateTime


class QueueReport(CamelModel):
    """Bir şikayet (US-30-S1). Hesabı silinen şikayetçide `reporter` null."""

    id: uuid.UUID
    reporter: UserSummary | None
    reason: Literal["spam", "harassment", "unsafe_behaviour", "fake_listing", "other"]
    comment: str | None
    created_at: IstanbulDateTime


class QueueSubject(CamelModel):
    type: Literal["listing", "message", "bio", "user", "club", "no_show"]
    id: uuid.UUID
    preview: str


ModerationFlagSource = Literal["gemini", "keyword_fallback", "gemini_recheck"]


class QueueItem(CamelModel):
    id: uuid.UUID
    kind: Literal["report", "flagged_content", "club_request", "no_show_dispute"]
    status: Literal["open", "resolved"]
    subject: QueueSubject
    concerned_user: UserSummary | None
    # Şikayet nedeni veya moderasyon sınıfı (FR-44).
    reason: str
    # İçeriği işaretleyen kontrol (yalnızca `flagged_content`; diğerlerinde null, #112).
    source: ModerationFlagSource | None = None
    # Aynı hedef için gelen şikayet sayısı (yalnızca `report`).
    report_count: int
    # Şikayetler ve şikayet edenler, en eskiden yeniye (yalnızca `report`; diğerlerinde boş).
    reports: list[QueueReport] = []
    available_actions: list[
        Literal["restore", "remove", "approve", "reject", "accept", "suspend", "ban"]
    ]
    decision: (
        Literal["restore", "remove", "approve", "reject", "accept", "suspend", "ban"] | None
    ) = None
    decision_reason: str | None = None
    created_at: IstanbulDateTime


class QueuePage(CamelModel):
    page: int
    page_size: int
    total_items: int
    items: list[QueueItem]


class CaseDecision(CamelModel):
    action: Literal["restore", "remove"]
    reason: str = Field(min_length=1, max_length=500)

    _strip_reason = field_validator("reason", mode="before")(_strip)


class ClubRequestDecision(CamelModel):
    """API sözleşmesi: ApproveRejectDecision. Reddederken gerekçe zorunludur (US-33-S2)."""

    decision: Literal["approve", "reject"]
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def blank_is_none(cls, value: object) -> object:
        value = _strip(value)
        return value or None


class SuspensionRequest(CamelModel):
    type: Literal["temporary", "permanent"]
    until: AwareDatetime | None = None
    reason: str = Field(min_length=1, max_length=500)

    _strip_reason = field_validator("reason", mode="before")(_strip)

    @model_validator(mode="after")
    def until_only_for_temporary(self) -> Self:
        if self.type == "temporary" and self.until is None:
            raise ValueError("Choose until when the account is suspended.")
        if self.type == "permanent" and self.until is not None:
            raise ValueError("A permanent ban has no end date.")
        return self


class SuspendedUser(CamelModel):
    """Askıdaki ya da yasaklı kullanıcı (FR-50.3). `until` ban'de null. Karar veren ve zamanı
    işlem kaydındaki (NFR-20) son askı/ban kararından gelir."""

    user: UserSummary
    status: Literal["suspended", "banned"]
    until: IstanbulDateTime | None
    reason: str | None
    decided_by: UserSummary | None
    decided_at: IstanbulDateTime | None


class SuspendedUserPage(CamelModel):
    page: int
    page_size: int
    total_items: int
    items: list[SuspendedUser]


class SuspensionOut(CamelModel):
    user_id: uuid.UUID
    status: Literal["suspended", "banned"]
    until: IstanbulDateTime | None
    cancelled_listings: int


class ReinstateRequest(CamelModel):
    """FR-50.3, NFR-20: hesabı geri açarken gerekçe zorunludur (1–500 karakter)."""

    reason: str = Field(min_length=1, max_length=500)

    _strip_reason = field_validator("reason", mode="before")(_strip)


ModerationCategoryName = Literal["spam", "harassment_or_hate", "sexual", "dangerous"]


class KeywordCreate(CamelModel):
    keyword: str = Field(min_length=2, max_length=100)
    category: ModerationCategoryName

    _strip_keyword = field_validator("keyword", mode="before")(_strip)


class KeywordOut(CamelModel):
    id: uuid.UUID
    keyword: str
    category: ModerationCategoryName
    created_at: IstanbulDateTime


class KeywordPage(CamelModel):
    page: int
    page_size: int
    total_items: int
    items: list[KeywordOut]


class AuditEntry(CamelModel):
    id: uuid.UUID
    moderator: UserSummary | None
    action: str
    target_type: str
    target_id: uuid.UUID
    reason: str | None
    created_at: IstanbulDateTime


class AuditPage(CamelModel):
    page: int
    page_size: int
    total_items: int
    items: list[AuditEntry]


class CaseBoardMessage(CamelModel):
    """Moderatörün vaka panosundaki mesaj (#170). Gövde her durumda görünür: moderatör
    silinen ve gizlenen mesajları da inceler."""

    id: uuid.UUID
    # Silinmiş kullanıcının mesajında null (FR-06).
    author: UserSummary | None
    body: str
    status: Literal["visible", "deleted", "hidden", "removed"]
    deleted_at: IstanbulDateTime | None
    # Vakanın konusu olan (şikayet edilen veya işaretlenen) mesaj.
    highlighted: bool
    created_at: IstanbulDateTime


class CaseBoardListing(CamelModel):
    id: uuid.UUID
    title: str


class CaseBoard(CamelModel):
    case_id: uuid.UUID
    listing: CaseBoardListing
    items: list[CaseBoardMessage]
    next_cursor: uuid.UUID | None
