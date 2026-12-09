"""Bekleyen AI moderasyon yeniden kontrolleri, kaynak değerleri ve yeni varsayılan kelimeler (#112)

* Yeni tablo: `pending_moderation_checks` (content_type, content_id, created_at).
  Gemini erişilemezken anahtar kelime yedeğiyle yayınlanan içeriklerin (listing, message, bio)
  arka plan adımında AI ile yeniden kontrol edilmesi için içerik başına tek kayıt tutar
  (PO kararı, 9 Dec 2026: önce yayınla, sonra yeniden kontrol et).
* `moderation_cases.source`: eski değerler yeni adlara taşınır (`ai_classification` → `gemini`,
  `keyword_list` → `keyword_fallback`).
* `moderation_keywords`: yalnızca bu PR'da eklenen yeni kalıplar sabit bir liste olarak eklenir
  (`ON CONFLICT (normalized) DO NOTHING`). Eski 25 kelime yeniden eklenmez, böylece moderatörün
  sildiği bir kelime geri gelmez; `downgrade` yalnızca bu yeni listeyi siler.

Revision ID: 0015_moderation_recheck
Revises: 0014_ratings_trust
Create Date: 2026-12-09
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op

revision: str = "0015_moderation_recheck"
down_revision: str | None = "0014_ratings_trust"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Yalnızca #112'de eklenen yeni kalıplar: (keyword, normalized, category).
# Uygulama kodundan import edilmez; eski 25 kelime burada yer almaz.
NEW_KEYWORDS: tuple[tuple[str, str, str], ...] = (
    # harassment_or_hate (TR)
    ("beyinsiz", "beyinsiz", "harassment_or_hate"),
    ("ezik", "ezik", "harassment_or_hate"),
    ("ahmak", "ahmak", "harassment_or_hate"),
    ("dangalak", "dangalak", "harassment_or_hate"),
    ("nerede oturduğunu biliyorum", "nerede oturdugunu biliyorum", "harassment_or_hate"),
    ("rezil ederim", "rezil ederim", "harassment_or_hate"),
    ("kimlik numarası", "kimlik numarasi", "harassment_or_hate"),
    # harassment_or_hate (EN)
    ("stupid", "stupid", "harassment_or_hate"),
    ("brainless", "brainless", "harassment_or_hate"),
    ("loser", "loser", "harassment_or_hate"),
    ("pathetic", "pathetic", "harassment_or_hate"),
    ("i know where you live", "i know where you live", "harassment_or_hate"),
    ("humiliate you", "humiliate you", "harassment_or_hate"),
    # spam (TR)
    ("kripto çekiliş", "kripto cekilis", "spam"),
    ("hesabınız askıya alındı", "hesabiniz askiya alindi", "spam"),
    ("kargo bedava", "kargo bedava", "spam"),
    ("diyet çay", "diyet cay", "spam"),
    ("kredi kartı bilgi", "kredi karti bilgi", "spam"),
    # spam (EN)
    ("free bet", "free bet", "spam"),
    ("welcome bonus", "welcome bonus", "spam"),
    ("buy followers", "buy followers", "spam"),
    ("account has been suspended", "account has been suspended", "spam"),
    ("free shipping", "free shipping", "spam"),
    ("detox tea", "detox tea", "spam"),
    ("credit card detail", "credit card detail", "spam"),
    # sexual
    ("nude", "nude", "sexual"),
    ("çıplak fotoğraf", "ciplak fotograf", "sexual"),
    # dangerous
    ("sell drugs", "sell drugs", "dangerous"),
)


def upgrade() -> None:
    op.create_table(
        "pending_moderation_checks",
        sa.Column("content_type", sa.String(20), primary_key=True),
        sa.Column("content_id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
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
                sa.bindparam("id", uuid.uuid4(), type_=sa.Uuid()),
                sa.bindparam("keyword", keyword, type_=sa.String(100)),
                sa.bindparam("normalized", normalized, type_=sa.String(100)),
                sa.bindparam("category", category, type_=sa.String(20)),
                sa.bindparam("created_at", now, type_=sa.DateTime(timezone=True)),
            )
        )


def downgrade() -> None:
    for _, normalized, _ in NEW_KEYWORDS:
        op.execute(
            sa.text("DELETE FROM moderation_keywords WHERE normalized = :normalized").bindparams(
                sa.bindparam("normalized", normalized, type_=sa.String(100))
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
