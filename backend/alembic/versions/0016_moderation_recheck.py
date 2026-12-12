"""Bekleyen AI moderasyon yeniden kontrolleri, kaynak değerleri ve yeni varsayılan kelimeler (#112)

* Yeni tablo: `pending_moderation_checks` (content_type, content_id, created_at, claimed_until).
  Sınıflandırıcı tanımlı ama o an erişilemezken anahtar kelime yedeğiyle yayınlanan içeriklerin
  (listing, message, bio) arka plan adımında AI ile yeniden kontrol edilmesi için içerik başına
  tek kayıt tutar (PO kararı, 9 Dec 2026: önce yayınla, sonra yeniden kontrol et). `claimed_until`
  eşzamanlı worker'ların aynı öğe için tekrarlanan Gemini çağrısı yapmasını önleyen kiralama
  süresidir.
* `moderation_cases.source`: eski değerler yeni adlara taşınır (`ai_classification` → `gemini`,
  `keyword_list` → `keyword_fallback`).
* `moderation_keywords`: yalnızca bu PR'da eklenen 19 yeni kalıp sabit bir liste olarak eklenir
  (`ON CONFLICT (normalized) DO NOTHING`). Eski 25 kelime yeniden eklenmez, böylece moderatörün
  sildiği bir kelime geri gelmez. Her yeni satır bu migration'a özgü sabit bir UUIDv5 kimliğiyle
  eklenir; `downgrade` yalnızca bu kimlikleri siler, dolayısıyla moderatörün önceden panelden
  eklediği aynı metinli satırlar (rastgele UUIDv4) silinmez.

Revision ID: 0016_moderation_recheck
Revises: 0015_push_deliveries
Create Date: 2026-12-09
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op

revision: str = "0016_moderation_recheck"
down_revision: str | None = "0015_push_deliveries"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Bu migration'ın eklediği satırları moderatörün önceden eklediği aynı metinli satırlardan
# ayırmak için sabit UUIDv5 ad alanı (downgrade yalnızca bu kimlikleri siler).
_KEYWORD_ID_NAMESPACE = uuid.UUID("7f3c8e2a-4d1b-4c6e-9a52-015112000015")

# Yalnızca #112'de eklenen yeni kalıplar: (keyword, normalized, category).
# Uygulama kodundan import edilmez; eski 25 kelime burada yer almaz.
NEW_KEYWORDS: tuple[tuple[str, str, str], ...] = (
    # harassment_or_hate (TR)
    ("beyinsiz", "beyinsiz", "harassment_or_hate"),
    ("ezik herif", "ezik herif", "harassment_or_hate"),
    ("ahmak", "ahmak", "harassment_or_hate"),
    ("dangalak", "dangalak", "harassment_or_hate"),
    ("rezil ederim", "rezil ederim", "harassment_or_hate"),
    # harassment_or_hate (EN)
    ("brainless", "brainless", "harassment_or_hate"),
    ("humiliate you", "humiliate you", "harassment_or_hate"),
    # spam (TR)
    ("kripto çekiliş", "kripto cekilis", "spam"),
    ("hesabınız askıya alındı", "hesabiniz askiya alindi", "spam"),
    ("kargo bedava", "kargo bedava", "spam"),
    ("diyet çay", "diyet cay", "spam"),
    # spam (EN)
    ("free bets", "free bets", "spam"),
    ("welcome bonus", "welcome bonus", "spam"),
    ("buy followers", "buy followers", "spam"),
    ("account has been suspended", "account has been suspended", "spam"),
    ("free shipping", "free shipping", "spam"),
    # sexual
    ("çıplak fotoğraf", "ciplak fotograf", "sexual"),
    ("send me a nude", "send me a nude", "sexual"),
    # dangerous
    ("sell drugs", "sell drugs", "dangerous"),
)


def _keyword_id(normalized: str) -> uuid.UUID:
    return uuid.uuid5(_KEYWORD_ID_NAMESPACE, normalized)


def upgrade() -> None:
    op.create_table(
        "pending_moderation_checks",
        sa.Column("content_type", sa.String(20), primary_key=True),
        sa.Column("content_id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claimed_until", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "content_type IN ('listing', 'message', 'bio')",
            name="ck_pending_moderation_checks_content_type",
        ),
    )
    op.create_index(
        "ix_pending_moderation_checks_created_at",
        "pending_moderation_checks",
        ["created_at"],
    )

    op.execute("UPDATE moderation_cases SET source = 'gemini' WHERE source = 'ai_classification'")
    op.execute(
        "UPDATE moderation_cases SET source = 'keyword_fallback' WHERE source = 'keyword_list'"
    )

    now = datetime.now(UTC)
    for keyword, normalized, category in NEW_KEYWORDS:
        op.execute(
            sa.text(
                "INSERT INTO moderation_keywords (id, keyword, normalized, category, created_at) "
                "VALUES (:id, :keyword, :normalized, :category, :created_at) "
                "ON CONFLICT (normalized) DO NOTHING"
            ).bindparams(
                sa.bindparam("id", _keyword_id(normalized), type_=sa.Uuid()),
                sa.bindparam("keyword", keyword, type_=sa.String(100)),
                sa.bindparam("normalized", normalized, type_=sa.String(100)),
                sa.bindparam("category", category, type_=sa.String(20)),
                sa.bindparam("created_at", now, type_=sa.DateTime(timezone=True)),
            )
        )


def downgrade() -> None:
    for _, normalized, _ in NEW_KEYWORDS:
        op.execute(
            sa.text("DELETE FROM moderation_keywords WHERE id = :id").bindparams(
                sa.bindparam("id", _keyword_id(normalized), type_=sa.Uuid())
            )
        )
    op.execute(
        "UPDATE moderation_cases SET source = 'ai_classification' "
        "WHERE source IN ('gemini', 'gemini_recheck')"
    )
    op.execute(
        "UPDATE moderation_cases SET source = 'keyword_list' WHERE source = 'keyword_fallback'"
    )
    op.drop_index("ix_pending_moderation_checks_created_at", table_name="pending_moderation_checks")
    op.drop_table("pending_moderation_checks")
