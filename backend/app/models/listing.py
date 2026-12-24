"""Aktivite ilanı (FR-10 – FR-13, FR-09).

`status` yalnızca saklanan durumu tutar (open, full, cancelled, ...). "started" saklanmaz,
başlangıç saatinden hesaplanır; moderasyon durumu ayrı sütundadır. Yanıtta gösterilen durum
`services/listing_service.effective_status()` ile bulunur.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import clock
from app.models.base import Base
from app.models.category import Category
from app.models.types import UtcDateTime
from app.models.university import University
from app.models.user import User

if TYPE_CHECKING:
    from app.models.club import Club
    from app.models.participation import JoinRequest


class ListingStatus(StrEnum):
    """Requirements Spec 2.1 notları. `under_review` ve `started` hesaplanır, saklanmaz."""

    DRAFT = "draft"
    UNDER_REVIEW = "under_review"
    OPEN = "open"
    FULL = "full"
    STARTED = "started"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ModerationStatus(StrEnum):
    VISIBLE = "visible"
    UNDER_REVIEW = "under_review"
    REMOVED = "removed"


class JoinMode(StrEnum):
    APPROVAL_REQUIRED = "approval_required"
    OPEN = "open"


class Audience(StrEnum):
    EVERYONE = "everyone"
    VERIFIED_STUDENTS = "verified_students"
    ONE_UNIVERSITY = "one_university"
    CLUB_MEMBERS = "club_members"


class Difficulty(StrEnum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class CostType(StrEnum):
    FREE = "free"
    ESTIMATED = "estimated"


def _enum(enum_cls: type[StrEnum]) -> Enum:
    """Değerleri (büyük harfli adları değil) VARCHAR olarak saklar; CHECK'ler __table_args__'ta."""
    return Enum(
        enum_cls,
        native_enum=False,
        create_constraint=False,
        length=20,
        values_callable=lambda members: [member.value for member in members],
    )


def _in(column: str, enum_cls: type[StrEnum]) -> str:
    values = ", ".join(f"'{member.value}'" for member in enum_cls)
    return f"{column} IN ({values})"


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (
        CheckConstraint("capacity >= 2", name="ck_listings_capacity"),
        # #171: organizatör dahil en az bu kadar kişi; kapasiteyi aşamaz.
        CheckConstraint(
            "min_participants IS NULL OR (min_participants >= 2 AND min_participants <= capacity)",
            name="ck_listings_min_participants",
        ),
        CheckConstraint("duration_minutes >= 15", name="ck_listings_duration"),
        CheckConstraint(
            "(cost_type = 'free' AND cost_amount IS NULL) "
            "OR (cost_type = 'estimated' AND cost_amount IS NOT NULL AND cost_amount >= 0)",
            name="ck_listings_cost",
        ),
        CheckConstraint(
            "(audience = 'one_university') = (restricted_university_id IS NOT NULL)",
            name="ck_listings_university",
        ),
        CheckConstraint(_in("status", ListingStatus), name="ck_listings_status"),
        CheckConstraint(
            _in("moderation_status", ModerationStatus), name="ck_listings_moderation_status"
        ),
        CheckConstraint(_in("join_mode", JoinMode), name="ck_listings_join_mode"),
        CheckConstraint(_in("audience", Audience), name="ck_listings_audience"),
        CheckConstraint(_in("difficulty", Difficulty), name="ck_listings_difficulty"),
        CheckConstraint(_in("cost_type", CostType), name="ck_listings_cost_type"),
        # Keşif (#30, WBS-8.1): yaklaşan ilanlar başlangıç saatine göre listelenir.
        Index("ix_listings_status_start_time", "status", "start_time"),
        # Günlük ilan sınırı (FR-55) ve "ilanlarım".
        Index("ix_listings_organizer_id_created_at", "organizer_id", "created_at"),
        # Kulüp sayfasındaki yaklaşan etkinlikler (FR-17.1).
        Index("ix_listings_club_id_start_time", "club_id", "start_time"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    organizer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE", name="fk_listings_organizer_id")
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("categories.id", name="fk_listings_category_id")
    )

    title: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    requirements: Mapped[str | None] = mapped_column(String(500))
    start_time: Mapped[datetime] = mapped_column(UtcDateTime)
    duration_minutes: Mapped[int] = mapped_column(Integer)
    capacity: Mapped[int] = mapped_column(Integer)
    # #171: başlangıca 3 saat kala organizatör + onaylı katılımcı sayısı bunun altındaysa ilan
    # sistem tarafından iptal edilir. Boşsa kural yoktur.
    min_participants: Mapped[int | None] = mapped_column(Integer)
    difficulty: Mapped[Difficulty] = mapped_column(_enum(Difficulty))

    # Tam buluşma noktası: yalnızca organizatör ve onaylı katılımcılar görür (FR-13).
    location_lat: Mapped[float] = mapped_column(Float)
    location_lng: Mapped[float] = mapped_column(Float)
    location_address: Mapped[str] = mapped_column(String(200))
    # Herkese gösterilen bölge (ilçe) ve merkezi; mesafeler bu merkezden ölçülür (FR-13).
    area_district: Mapped[str] = mapped_column(String(60))
    area_city: Mapped[str] = mapped_column(String(60))
    area_center_lat: Mapped[float] = mapped_column(Float)
    area_center_lng: Mapped[float] = mapped_column(Float)

    cost_type: Mapped[CostType] = mapped_column(_enum(CostType))
    cost_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))

    join_mode: Mapped[JoinMode] = mapped_column(_enum(JoinMode))
    audience: Mapped[Audience] = mapped_column(_enum(Audience), default=Audience.EVERYONE)
    restricted_university_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("universities.id", name="fk_listings_restricted_university_id")
    )
    # Resmi kulüp etkinliği (FR-16, #40). Yayımlandıktan sonra değişmez.
    club_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("clubs.id", name="fk_listings_club_id")
    )

    status: Mapped[ListingStatus] = mapped_column(_enum(ListingStatus), default=ListingStatus.OPEN)
    moderation_status: Mapped[ModerationStatus] = mapped_column(
        _enum(ModerationStatus), default=ModerationStatus.VISIBLE
    )
    # FR-26: bu andan önce onaylanan katılımcılar son dakika cezası almadan ayrılabilir.
    schedule_changed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    cancel_reason: Mapped[str | None] = mapped_column(String(300))
    cancelled_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # FR-37.2: organizatör, onaylı katılımcısı varken başlangıca 24 saatten az kala iptal etti;
    # güven puanında ceza (#49).
    late_cancellation: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # #171: en az katılımcı sayısına ulaşılmadığı için sistem iptal etti (cezasız, FR-37.2).
    cancelled_by_system: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=lambda: clock.now(), server_default=func.now()
    )

    organizer: Mapped[User] = relationship(lazy="joined")
    category: Mapped[Category] = relationship(lazy="joined")
    restricted_university: Mapped[University | None] = relationship(lazy="joined")
    club: Mapped["Club | None"] = relationship()
    # Kapasite ve bakan kullanıcının ilişkisi için (#34). Sayı kapasiteyle sınırlıdır.
    join_requests: Mapped[list["JoinRequest"]] = relationship(
        back_populates="listing", lazy="selectin", order_by="JoinRequest.requested_at"
    )
