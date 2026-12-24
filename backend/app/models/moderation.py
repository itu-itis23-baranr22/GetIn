"""Moderasyon kuyruğu, şikayetler, anahtar kelimeler ve moderatör işlem kaydı
(WBS-15.1, #51; FR-45 – FR-50, NFR-20)."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.types import UtcDateTime

CONTENT_TYPES = ("listing", "message", "bio", "user", "club", "no_show")
PENDING_CONTENT_TYPES = ("listing", "message", "bio")
CASE_KINDS = ("flagged_content", "report", "club_request", "no_show_dispute")
# `suspend` ve `ban`: kullanıcı şikayeti, askıya alma veya ban ile kapandı (FR-50).
CASE_DECISIONS = ("restore", "remove", "approve", "reject", "accept", "suspend", "ban")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class ModerationCaseRecord(Base):
    """Kuyruktaki bir öğe (domain modelinde ModerationCase).

    `flagged_content`: otomatik denetimin işaretlediği içerik; `reason` moderasyon sınıfıdır.
    `report`: kullanıcı şikayetleri; aynı hedef için açık tek kayıt vardır, şikayetler
    `reports` tablosunda ona bağlanır ve `reason` ilk şikayetin nedenidir.
    `club_request`: onay bekleyen kulüp (FR-51); `content_id` kulübün id'sidir ve karar
    `approve` / `reject` olur.
    `no_show_dispute`: no-show itirazı (FR-57.3); `content_type` `no_show`, `content_id`
    itirazın id'sidir ve karar `accept` / `reject` olur (#49).
    """

    __tablename__ = "moderation_cases"
    __table_args__ = (
        CheckConstraint(_in("kind", CASE_KINDS), name="ck_moderation_cases_kind"),
        CheckConstraint(
            _in("content_type", CONTENT_TYPES), name="ck_moderation_cases_content_type"
        ),
        CheckConstraint(_in("status", ("open", "resolved")), name="ck_moderation_cases_status"),
        CheckConstraint(
            f"decision IS NULL OR {_in('decision', CASE_DECISIONS)}",
            name="ck_moderation_cases_decision",
        ),
        Index("ix_moderation_cases_status_created_at", "status", "created_at"),
        Index("ix_moderation_cases_content", "content_type", "content_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(20))
    content_type: Mapped[str] = mapped_column(String(20))
    content_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    reason: Mapped[str] = mapped_column(String(40))
    # gemini, keyword_fallback, gemini_recheck, report, club_request veya dispute
    source: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(10), default="open")
    decision: Mapped[str | None] = mapped_column(String(10))
    decision_reason: Mapped[str | None] = mapped_column(String(500))
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL", name="fk_moderation_cases_decided_by_id")
    )
    decided_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class Report(Base):
    """Kullanıcı şikayeti (FR-47). Aynı kullanıcı aynı hedefi açık kayıt varken iki kez
    şikayet edemez (US-29-S2)."""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(
            _in("target_type", ("listing", "message", "user")), name="ck_reports_target_type"
        ),
        CheckConstraint(
            _in("reason", ("spam", "harassment", "unsafe_behaviour", "fake_listing", "other")),
            name="ck_reports_reason",
        ),
        UniqueConstraint("case_id", "reporter_id", name="uq_reports_case_reporter"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("moderation_cases.id", ondelete="CASCADE", name="fk_reports_case_id")
    )
    reporter_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL", name="fk_reports_reporter_id")
    )
    target_type: Mapped[str] = mapped_column(String(10))
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    reason: Mapped[str] = mapped_column(String(20))
    comment: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class ModerationKeyword(Base):
    """Otomatik sınıflandırma çalışmadığında kullanılan anahtar kelimeler (FR-46)."""

    __tablename__ = "moderation_keywords"
    __table_args__ = (
        UniqueConstraint("normalized", name="uq_moderation_keywords_normalized"),
        CheckConstraint(
            _in("category", ("spam", "harassment_or_hate", "sexual", "dangerous")),
            name="ck_moderation_keywords_category",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    keyword: Mapped[str] = mapped_column(String(100))
    # Karşılaştırma biçimi (küçük harf, Türkçe harfsiz); aynı kelime iki kez eklenmesin.
    normalized: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


AUDIT_ACTIONS = (
    "restore",
    "remove",
    "suspend",
    "ban",
    "reinstate",
    "club_approve",
    "club_reject",
    "dispute_accept",
    "dispute_reject",
    "domain_add",
    "domain_remove",
    "keyword_add",
    "keyword_remove",
    # Moderatör bir vakanın panosunu açtı (#170); target_type "listing", reason "case <id>".
    "view_board",
)


class ModeratorAction(Base):
    """Her moderatör kararının kaydı (NFR-20): kim, ne zaman, neye, neden."""

    __tablename__ = "moderator_actions"
    __table_args__ = (
        CheckConstraint(_in("action", AUDIT_ACTIONS), name="ck_moderator_actions_action"),
        Index("ix_moderator_actions_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    moderator_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL", name="fk_moderator_actions_moderator_id")
    )
    action: Mapped[str] = mapped_column(String(20))
    target_type: Mapped[str] = mapped_column(String(20))
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class PendingModerationCheck(Base):
    """Gemini erişilemezken anahtar kelime yedeğiyle yayınlanan ve AI yeniden kontrolü
    bekleyen içerik (#112; PO kararı, 9 Dec 2026: önce yayınla, sonra yeniden kontrol et).

    Aynı içerik için tek kayıt tutulur (birincil anahtar: content_type + content_id).
    İçerik düzenlenirse arka plan adımı güncel metni okur; silinmiş içerik atlanır.
    """

    __tablename__ = "pending_moderation_checks"
    __table_args__ = (
        CheckConstraint(
            _in("content_type", PENDING_CONTENT_TYPES),
            name="ck_pending_moderation_checks_content_type",
        ),
        Index("ix_pending_moderation_checks_created_at", "created_at"),
    )

    content_type: Mapped[str] = mapped_column(String(20), primary_key=True)
    content_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    # Eşzamanlı worker'ların aynı öğe için tekrarlanan Gemini çağrısı yapmasını önleyen kira (#124).
    claimed_until: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True, default=None)
