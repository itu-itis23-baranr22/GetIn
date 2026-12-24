"""Güven puanı, "Often cancels" rozeti ve engelleme (WBS-11.1, #49; FR-35 – FR-38, FR-54).

Güven puanı saklanmaz, her okumada kaynak kayıtlardan hesaplanır:

* Puanlar: yalnızca puanlama penceresi kapanmış etkinliklerin puanları sayılır (FR-35.1). En az
  3 puan yoksa puan gösterilmez, kullanıcı "New member"dır (FR-35.2).
* Cezalar (FR-37): her no-show için `NO_SHOW_PENALTY`, katılımcının her son dakika iptali ve
  organizatörün her geç iptali için `LATE_CANCELLATION_PENALTY`. Kabul edilen itiraz no-show'u
  kaldırır (yoklama `attended` olur), ceza da kendiliğinden kalkar (FR-36.3).
* Puan = puan ortalaması - cezalar, 0 ile 5 arasında, bir ondalık (FR-36.1, FR-36.2). Her olay
  kendi kaydından bir kez sayıldığı için iki kez cezalandırılamaz.
* Rozet: son 90 günde en az 3 son dakika iptali, geç iptal veya no-show (FR-54). Yeni üyelerde de
  aynı kural geçerlidir; olayı olmayan yeni üyede rozet yoktur (US-42-S4).

Engelleme (FR-38): engellenen kullanıcı keşifte, aramada ve önerilerde engelleyenin ilanlarını
görmez; iki taraf da diğerinin etkinliğine yeni katılım isteği gönderemez. Önceki katılımlar
kalır (FR-38.3).
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, and_, delete, event, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError, field_error
from app.models.listing import Listing
from app.models.participation import JoinRequest, JoinRequestStatus
from app.models.trust import Attendance, AttendanceStatus, Block, Rating
from app.models.user import User
from app.repositories import users
from app.schemas.user import Trust

# Etkinlik bittikten sonra organizatörün yoklama süresi (FR-33.2); bitince yoklama kesinleşir ve
# puanlama penceresi açılır (FR-33.3, FR-34.1).
ATTENDANCE_WINDOW = timedelta(hours=24)
# Puanlama penceresi etkinliğin bitişinden 72 saat sonra kapanır (US-24-S2).
RATING_WINDOW_CLOSES_AFTER_END = timedelta(hours=72)
# Puan gösterilmeden önce gereken puan sayısı (FR-35.2).
MIN_RATINGS = 3
# Ceza değerleri (FR-37). Requirements Spec: değerler Software Design Report'ta sabitlenir.
NO_SHOW_PENALTY = 0.5
LATE_CANCELLATION_PENALTY = 0.25
# Üst üste işaretlenen pano mesajlarıyla otomatik çıkarılma cezası.
MODERATION_REMOVAL_PENALTY = 0.5
MODERATION_REMOVAL_REASON = "Removed automatically after repeated flagged messages."
# "Often cancels" rozeti (FR-54).
OFTEN_CANCELS_EVENTS = 3
OFTEN_CANCELS_PERIOD = timedelta(days=90)
MIN_SCORE = 0.0
MAX_SCORE = 5.0


# ───────── zamanlar ─────────


def ends_at(listing: Listing) -> datetime:
    return listing.start_time + timedelta(minutes=listing.duration_minutes)


def attendance_closes_at(listing: Listing) -> datetime:
    """Yoklamanın kesinleştiği an; puanlama penceresi bu anda açılır (FR-33.3, FR-34.1)."""
    return ends_at(listing) + ATTENDANCE_WINDOW


def rating_window_closes_at(listing: Listing) -> datetime:
    return ends_at(listing) + RATING_WINDOW_CLOSES_AFTER_END


# ───────── güven puanı ─────────


@dataclass(frozen=True)
class _Penalties:
    no_shows: int
    late_cancellations: int
    moderation_removals: int
    recent_events: int

    @property
    def total(self) -> float:
        return (
            self.no_shows * NO_SHOW_PENALTY
            + self.late_cancellations * LATE_CANCELLATION_PENALTY
            + self.moderation_removals * MODERATION_REMOVAL_PENALTY
        )


def _counted_ratings(db: Session, user_id: uuid.UUID, now: datetime) -> list[int]:
    """Puanlama penceresi kapanmış etkinliklerde aldığı puanlar (FR-35.1)."""
    rows = db.execute(
        select(Rating.stars, Listing.start_time, Listing.duration_minutes)
        .join(Listing, Listing.id == Rating.listing_id)
        .where(Rating.ratee_id == user_id)
    ).all()
    return [
        stars
        for stars, start, minutes in rows
        if start + timedelta(minutes=minutes) + RATING_WINDOW_CLOSES_AFTER_END <= now
    ]


def _penalties(db: Session, user_id: uuid.UUID, now: datetime) -> _Penalties:
    """FR-37 olayları ve son 90 gündekilerin sayısı (FR-54)."""
    since = now - OFTEN_CANCELS_PERIOD
    # No-show: olay anı etkinliğin bitişi.
    no_shows = db.execute(
        select(Listing.start_time, Listing.duration_minutes)
        .join(Attendance, Attendance.listing_id == Listing.id)
        .where(Attendance.user_id == user_id, Attendance.status == AttendanceStatus.NO_SHOW)
    ).all()
    no_show_times = [start + timedelta(minutes=minutes) for start, minutes in no_shows]
    # Katılımcının son dakika iptalleri (FR-26, FR-37.1); ilan başına en fazla bir.
    left = db.execute(
        select(JoinRequest.last_minute_cancelled_at, JoinRequest.updated_at).where(
            JoinRequest.applicant_id == user_id, JoinRequest.last_minute_cancellation.is_(True)
        )
    ).all()
    left_times = [at or updated for at, updated in left]
    # Organizatörün geç iptalleri (FR-37.2).
    cancelled = db.scalars(
        select(Listing.cancelled_at).where(
            Listing.organizer_id == user_id, Listing.late_cancellation.is_(True)
        )
    ).all()
    late_times = [*left_times, *cancelled]
    recent = sum(1 for at in (*no_show_times, *late_times) if at is not None and at > since)
    moderation_removals = (
        db.scalar(
            select(func.count())
            .select_from(JoinRequest)
            .where(
                JoinRequest.applicant_id == user_id,
                JoinRequest.status == JoinRequestStatus.REMOVED,
                JoinRequest.reason == MODERATION_REMOVAL_REASON,
            )
        )
        or 0
    )
    return _Penalties(
        no_shows=len(no_show_times),
        late_cancellations=len(late_times),
        moderation_removals=moderation_removals,
        recent_events=recent,
    )


def score_from(ratings: list[int], penalty: float) -> float | None:
    """FR-35.2, FR-36: en az 3 puan yoksa None; varsa ortalama - ceza, 0 ile 5 arasında."""
    if len(ratings) < MIN_RATINGS:
        return None
    score = sum(ratings) / len(ratings) - penalty
    return round(min(max(score, MIN_SCORE), MAX_SCORE), 1)


# Aynı yanıtta aynı kullanıcı birçok kez görünebilir (ör. panodaki mesajlar): puan oturum başına
# bir kez hesaplanır. Commit ve rollback'te silinir, yani yanıt değişiklikten sonra kurulduğu
# sürece güncel puanı gösterir.
_CACHE_KEY = "trust_cache"


@event.listens_for(Session, "after_commit")
@event.listens_for(Session, "after_rollback")
def _forget_cached_trust(session: Session) -> None:
    session.info.pop(_CACHE_KEY, None)


def trust_of(db: Session | None, user: User, now: datetime | None = None) -> Trust:
    """Kullanıcının güven puanı ve rozeti. Silinmiş hesaplarda ve oturum yoksa varsayılan.
    `now` verilmezse sonuç oturumda saklanır (bkz. _CACHE_KEY)."""
    if db is None or user.is_deleted:
        return Trust()
    cache: dict[uuid.UUID, Trust] | None = None
    if now is None:
        cache = db.info.setdefault(_CACHE_KEY, {})
        if user.id in cache:
            return cache[user.id]
        now = clock.now()
    ratings = _counted_ratings(db, user.id, now)
    penalties = _penalties(db, user.id, now)
    score = score_from(ratings, penalties.total)
    trust = Trust(
        score=score,
        rating_count=len(ratings),
        is_new_member=score is None,
        often_cancels=penalties.recent_events >= OFTEN_CANCELS_EVENTS,
    )
    if cache is not None:
        cache[user.id] = trust
    return trust


# ───────── engelleme (FR-38) ─────────


def blocked_by(db: Session, blocker_id: uuid.UUID, blocked_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(Block.blocker_id).where(
                Block.blocker_id == blocker_id, Block.blocked_id == blocked_id
            )
        )
        is not None
    )


def blocked_between(db: Session, first: uuid.UUID, second: uuid.UUID) -> bool:
    """FR-38.2: iki kullanıcıdan biri diğerini engellemiş mi."""
    return (
        db.scalar(
            select(Block.blocker_id).where(
                or_(
                    and_(Block.blocker_id == first, Block.blocked_id == second),
                    and_(Block.blocker_id == second, Block.blocked_id == first),
                )
            )
        )
        is not None
    )


def organizer_did_not_block(viewer_id: uuid.UUID) -> ColumnElement[bool]:
    """FR-38.1 (SQL): ilanın organizatörü bakan kullanıcıyı engellememiş."""
    return ~(
        select(Block.blocker_id)
        .where(Block.blocker_id == Listing.organizer_id, Block.blocked_id == viewer_id)
        .exists()
    )


def no_block_with_organizer(user_id: uuid.UUID) -> ColumnElement[bool]:
    """FR-38.2 (SQL): kullanıcı ile ilanın organizatörü arasında hiçbir yönde engelleme yok."""
    return ~(
        select(Block.blocker_id)
        .where(
            or_(
                and_(Block.blocker_id == Listing.organizer_id, Block.blocked_id == user_id),
                and_(Block.blocker_id == user_id, Block.blocked_id == Listing.organizer_id),
            )
        )
        .exists()
    )


def _not_found_user() -> ApiError:
    return ApiError(404, "NOT_FOUND", "Not found", "This user does not exist.")


def block(db: Session, user: User, target_id: uuid.UUID) -> None:
    """Idempotent. Kendini engellemek 422, var olmayan veya silinmiş hesap 404."""
    if target_id == user.id:
        raise field_error("userId", "own_account", "You cannot block yourself.")
    target = users.get_by_id(db, target_id)
    if target is None or target.is_deleted:
        raise _not_found_user()
    if blocked_by(db, user.id, target_id):
        return
    db.add(Block(blocker_id=user.id, blocked_id=target_id, created_at=clock.now()))
    try:
        db.commit()
    except IntegrityError:  # Aynı engelleme eşzamanlı ikinci kez geldi: sonuç aynı.
        db.rollback()


def unblock(db: Session, user: User, target_id: uuid.UUID) -> None:
    """Idempotent; engellenmemiş kullanıcı için de 204. Var olmayan hesap 404."""
    if users.get_by_id(db, target_id) is None:
        raise _not_found_user()
    db.execute(delete(Block).where(Block.blocker_id == user.id, Block.blocked_id == target_id))
    db.commit()


def my_blocks(db: Session, user: User, page: int, page_size: int) -> tuple[list[User], int]:
    """Engellediğim kullanıcılar, en son engellenen önce. Silinmiş hesaplar listelenmez."""
    query = (
        select(Block)
        .join(User, User.id == Block.blocked_id)
        .where(Block.blocker_id == user.id, User.deleted_at.is_(None))
    )
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        query.order_by(Block.created_at.desc(), Block.blocked_id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return [row.blocked for row in rows], total or 0


def delete_blocks_of(db: Session, user_id: uuid.UUID) -> None:
    """Hesap silmede (FR-06.1): kullanıcının engellediği ve onu engelleyen kayıtlar. Commit
    çağırana aittir."""
    db.execute(delete(Block).where(or_(Block.blocker_id == user_id, Block.blocked_id == user_id)))
