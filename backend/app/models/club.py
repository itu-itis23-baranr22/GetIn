"""Kulüpler ve kulüp üyeleri (FR-14, FR-51; WBS-7.1 #40 ve WBS-15.1 #51).

Bu modül kulüp başvurusunu ve moderatör onayını kapsar: doğrulanmış öğrenci başvurur, kulüp
`pending` olarak yalnızca başvurana ve moderatörlere görünür; onaylanınca `active` olur ve
başvuran ilk yönetici olarak `club_members`'a yazılır. Üyelik istekleri, üye yönetimi ve
resmi etkinlikler #40'ta eklenecek.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.types import UtcDateTime

if TYPE_CHECKING:
    from app.models.university import University


class ClubStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    REJECTED = "rejected"


class ClubRole(StrEnum):
    ADMIN = "admin"
    MEMBER = "member"


OPEN_STATUSES = "status IN ('pending', 'active')"


class Club(Base):
    __tablename__ = "clubs"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'active', 'rejected')", name="ck_clubs_status"),
        Index("ix_clubs_university_id_status", "university_id", "status"),
        # Bir üniversitede aynı adla tek aktif veya bekleyen kulüp; reddedilen ad yeniden
        # başvurulabilir.
        Index(
            "uq_clubs_university_id_name_key",
            "university_id",
            "name_key",
            unique=True,
            postgresql_where=text(OPEN_STATUSES),
            sqlite_where=text(OPEN_STATUSES),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    # Karşılaştırma biçimi (moderation.text.normalize): küçük harf, Türkçe harfsiz.
    name_key: Mapped[str] = mapped_column(String(100))
    university_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("universities.id", name="fk_clubs_university_id")
    )
    description: Mapped[str] = mapped_column(String(2000))
    logo_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(10), default=ClubStatus.PENDING.value)
    # Başvuran; hesap silinirse bağlantı kalkar.
    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL", name="fk_clubs_requested_by_id")
    )
    decided_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)

    university: Mapped["University"] = relationship(lazy="joined")


class ClubMember(Base):
    """Kulüp üyeliği ve rolü (FR-14.2: başvuran ilk yöneticidir)."""

    __tablename__ = "club_members"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'member')", name="ck_club_members_role"),
        Index("ix_club_members_user_id", "user_id"),
    )

    club_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("clubs.id", ondelete="CASCADE", name="fk_club_members_club_id"),
        primary_key=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE", name="fk_club_members_user_id"),
        primary_key=True,
    )
    role: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
