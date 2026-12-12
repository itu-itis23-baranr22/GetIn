"""Moderasyon servisinin veritabanı tarafı (#51): kuyruk ve anahtar kelime listesi.

`app.moderation` modülünün `ModerationQueue` ve `KeywordStore` arayüzlerini uygular; bellek
içi sürümlerin yerini alır. İşaretlenen içerik, onu doğuran değişiklikle aynı işlemde kuyruğa
yazılır (commit çağırana aittir). Moderatörün eklediği kelime bir sonraki denetimde kullanılır.
"""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import clock
from app.models.moderation import (
    ModerationCaseRecord,
    ModerationKeyword,
    PendingModerationCheck,
)
from app.moderation import (
    CaseStatus,
    CheckSource,
    ContentType,
    Keyword,
    ModerationCase,
    ModerationCategory,
)


def _case(record: ModerationCaseRecord) -> ModerationCase:
    return ModerationCase(
        case_id=str(record.id),
        content_type=ContentType(record.content_type),
        content_id=str(record.content_id),
        category=ModerationCategory(record.reason),
        source=CheckSource(record.source),
        status=CaseStatus(record.status),
        created_at=record.created_at,
    )


class DbModerationQueue:
    def __init__(self, db: Session) -> None:
        self._db = db

    def flag(
        self,
        content_type: ContentType,
        content_id: str,
        category: ModerationCategory,
        source: CheckSource,
    ) -> ModerationCase:
        """İçerik başına tek açık kayıt (DR-10): yeniden işaretlenirse kayıt güncellenir."""
        content_uuid = uuid.UUID(content_id)
        record = self._db.scalar(
            select(ModerationCaseRecord).where(
                ModerationCaseRecord.kind == "flagged_content",
                ModerationCaseRecord.content_type == content_type.value,
                ModerationCaseRecord.content_id == content_uuid,
                ModerationCaseRecord.status == "open",
            )
        )
        if record is None:
            record = ModerationCaseRecord(
                id=uuid.uuid4(),
                kind="flagged_content",
                content_type=content_type.value,
                content_id=content_uuid,
                status="open",
                created_at=clock.now(),
            )
            self._db.add(record)
        record.reason = category.value
        record.source = source.value
        return _case(record)

    def get(self, case_id: str) -> ModerationCase | None:
        record = self._db.get(ModerationCaseRecord, uuid.UUID(case_id))
        return _case(record) if record and record.kind == "flagged_content" else None

    def open_cases(self) -> list[ModerationCase]:
        records = self._db.scalars(
            select(ModerationCaseRecord)
            .where(
                ModerationCaseRecord.kind == "flagged_content",
                ModerationCaseRecord.status == "open",
            )
            .order_by(ModerationCaseRecord.created_at)
        )
        return [_case(r) for r in records]


class DbKeywordStore:
    def __init__(self, db: Session) -> None:
        self._db = db

    def all(self) -> list[Keyword]:
        rows = self._db.scalars(select(ModerationKeyword).order_by(ModerationKeyword.keyword))
        return [Keyword(row.keyword, ModerationCategory(row.category)) for row in rows]


class DbPendingModerationStore:
    """Gemini erişilemezken anahtar kelime yedeğiyle yayınlanan içerikleri tutar (#112).

    Aynı (content_type, content_id) için tek satır tutulur; eşzamanlı düzenlemelerde benzersizlik
    hatası çıkmaması ve varsa eski ayırma kirasının (`claimed_until`) temizlenmesi için
    `ON CONFLICT DO UPDATE` kullanılır (`created_at` korunur).
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, content_type: ContentType, content_id: str) -> None:
        content_uuid = uuid.UUID(content_id)
        values = {
            "content_type": content_type.value,
            "content_id": content_uuid,
            "created_at": clock.now(),
            "claimed_until": None,
        }
        dialect = self._db.get_bind().dialect.name
        if dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert

            self._db.execute(
                insert(PendingModerationCheck)
                .values(**values)
                .on_conflict_do_update(
                    index_elements=["content_type", "content_id"],
                    set_={"claimed_until": None},
                )
            )
        elif dialect == "sqlite":
            from sqlalchemy.dialects.sqlite import insert

            self._db.execute(
                insert(PendingModerationCheck)
                .values(**values)
                .on_conflict_do_update(
                    index_elements=["content_type", "content_id"],
                    set_={"claimed_until": None},
                )
            )
        else:
            existing = self._db.get(PendingModerationCheck, (content_type.value, content_uuid))
            if existing is None:
                self._db.add(PendingModerationCheck(**values))
            else:
                existing.claimed_until = None

    def remove(self, content_type: ContentType, content_id: str) -> None:
        content_uuid = uuid.UUID(content_id)
        self._db.execute(
            delete(PendingModerationCheck).where(
                PendingModerationCheck.content_type == content_type.value,
                PendingModerationCheck.content_id == content_uuid,
            )
        )
