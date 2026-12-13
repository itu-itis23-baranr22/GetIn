"""Kulüpler: başvuru, üyelik, yöneticiler ve resmi etkinlik yetkisi (FR-14 – FR-17; #40).

* Yalnızca doğrulanmış öğrenci, doğrulandığı üniversite için kulüp başvurusu yapabilir.
* Başvuru `pending` kulüp olarak kaydedilir ve aynı işlemde moderasyon kuyruğuna girer (FR-48).
* Onay bekleyen veya reddedilen kulüp yalnızca başvurana ve moderatörlere görünür.
* Giriş yapmış her kullanıcı aktif kulübe üyelik isteği gönderebilir (FR-17.2); yöneticiler kabul
  veya reddeder, üye çıkarır ve başka üyeleri yönetici yapar (FR-15.1 – FR-15.4).
* Yönetici, kulübün üniversitesinde doğrulanmış öğrencidir (UT-05, FR-14.1; #110): yalnızca böyle
  bir üye yönetici yapılabilir.
* Kulübün her zaman en az bir yöneticisi olur (FR-15.5). Son yönetici hesabını silerse kulübün
  üniversitesinde doğrulanmış en eski üye yönetici olur; böyle bir üye yoksa kulüp kapanır.
* Yalnızca yöneticiler kulüp adına etkinlik yayımlar (FR-16.1).

Kilitler: üye listesini değiştiren her işlem kulüp satırını `FOR NO KEY UPDATE` ile kilitler; sıra
kullanıcı → kulüp → ilan → üye satırıdır (hesap silme de aynı sırayı kullanır). Bu kilit, kulübe
veya kullanıcıya yabancı anahtarla bağlanan kayıtları (üye, bildirim, ilan) bekletmez.

Moderatör kararı moderation_admin.decide_club_request'te (FR-51).
"""

import uuid
from datetime import datetime

from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError, field_error, unauthenticated
from app.models.club import Club, ClubMember, ClubRole, ClubStatus, MembershipRequest
from app.models.club import MembershipRequestStatus as RequestStatus
from app.models.moderation import ModerationCaseRecord
from app.models.university import University
from app.models.user import User, UserRole
from app.moderation.text import normalize
from app.services import notification_service as notices
from app.services import participation_service


def _not_found() -> ApiError:
    return ApiError(404, "NOT_FOUND", "Not found", "This club does not exist.")


def _name_taken() -> ApiError:
    return ApiError(
        409,
        "ALREADY_EXISTS",
        "Club exists",
        "A club with this name already exists or is awaiting approval at this university.",
    )


def request_club(
    db: Session, user: User, name: str, university_id: uuid.UUID, description: str
) -> Club:
    if user.verified_university_id is None:
        raise ApiError(
            403,
            "NOT_VERIFIED_STUDENT",
            "Verification required",
            "Verify your school email address before requesting a club account.",
        )
    if db.get(University, university_id) is None:
        raise field_error("universityId", "not_found", "This university does not exist.")
    if university_id != user.verified_university_id:
        raise field_error(
            "universityId",
            "other_university",
            "You can request a club only at the university you are verified at.",
        )
    name_key = normalize(name)
    taken = db.scalar(
        select(Club.id).where(
            Club.university_id == university_id,
            Club.name_key == name_key,
            Club.status.in_([ClubStatus.PENDING.value, ClubStatus.ACTIVE.value]),
        )
    )
    if taken is not None:
        raise _name_taken()
    now = clock.now()
    club = Club(
        id=uuid.uuid4(),
        name=name,
        name_key=name_key,
        university_id=university_id,
        description=description,
        status=ClubStatus.PENDING.value,
        requested_by_id=user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(club)
    db.add(
        ModerationCaseRecord(
            id=uuid.uuid4(),
            kind="club_request",
            content_type="club",
            content_id=club.id,
            reason="club_request",
            source="club_request",
            status="open",
            created_at=now,
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:  # Aynı adla eşzamanlı iki başvuru.
        db.rollback()
        raise _name_taken() from exc
    db.refresh(club)
    return club


REQUESTER_DELETED_REASON = "The requester deleted their account."


def remove_user(db: Session, user_id: uuid.UUID, now: datetime) -> None:
    """Hesap silme (FR-06.1): kullanıcının kulüp üyelikleri ve üyelik istekleri silinir; onay
    bekleyen kulüp başvuruları reddedilmiş sayılır ve kuyruktan çıkar. Kulüpler önceden
    `lock_clubs_of` ile kilitlenmiş olmalı. Commit çağırana aittir."""
    club_ids = db.scalars(select(ClubMember.club_id).where(ClubMember.user_id == user_id)).all()
    db.execute(delete(ClubMember).where(ClubMember.user_id == user_id))
    db.execute(delete(MembershipRequest).where(MembershipRequest.user_id == user_id))
    for club_id in club_ids:
        _keep_an_admin(db, club_id, now)
    pending = db.scalars(
        select(Club).where(Club.requested_by_id == user_id, Club.status == ClubStatus.PENDING.value)
    ).all()
    for club in pending:
        club.status = ClubStatus.REJECTED.value
        club.decided_at = now
        club.updated_at = now
        cases = db.scalars(
            select(ModerationCaseRecord).where(
                ModerationCaseRecord.kind == "club_request",
                ModerationCaseRecord.content_id == club.id,
                ModerationCaseRecord.status == "open",
            )
        ).all()
        for record in cases:
            record.status = "resolved"
            record.decision = "reject"
            record.decision_reason = REQUESTER_DELETED_REASON
            record.decided_at = now


def _keep_an_admin(db: Session, club_id: uuid.UUID, now: datetime) -> None:
    """FR-15.5: yöneticisi kalmayan kulüpte, kulübün üniversitesinde doğrulanmış en eski üye
    yönetici olur (#110). Böyle bir üye yoksa kulüp, üyesi kalmamış gibi kapanır (`rejected`:
    görünmez, adı yeniden kullanılabilir)."""
    if admin_count(db, club_id) > 0:
        return
    club = db.get(Club, club_id)
    heir = db.scalar(
        select(ClubMember)
        .join(User, User.id == ClubMember.user_id)
        .where(
            ClubMember.club_id == club_id,
            User.verified_university_id == club.university_id,
        )
        .order_by(ClubMember.created_at, ClubMember.user_id)
        .limit(1)
    )
    if heir is not None:
        heir.role = ClubRole.ADMIN.value
        return
    club.status = ClubStatus.REJECTED.value
    club.updated_at = now
    db.execute(delete(MembershipRequest).where(MembershipRequest.club_id == club_id))


def can_view(club: Club, viewer: User | None) -> bool:
    if club.status == ClubStatus.ACTIVE.value:
        return True
    return viewer is not None and (
        viewer.role is UserRole.MODERATOR or viewer.id == club.requested_by_id
    )


def get_visible(db: Session, club_id: uuid.UUID, viewer: User | None) -> Club:
    club = db.get(Club, club_id)
    if club is None or not can_view(club, viewer):
        raise _not_found()
    return club


def member_count(db: Session, club: Club) -> int:
    return db.scalar(
        select(func.count()).select_from(ClubMember).where(ClubMember.club_id == club.id)
    )


def viewer_role(db: Session, club: Club, viewer: User | None) -> str:
    if viewer is None:
        return "none"
    role = db.scalar(
        select(ClubMember.role).where(
            ClubMember.club_id == club.id, ClubMember.user_id == viewer.id
        )
    )
    return role or "none"


def viewer_request_status(db: Session, club: Club, viewer: User | None) -> str | None:
    """Son üyelik isteğinin durumu. Kabul edilip sonra kulüpten ayrılan kullanıcı için None:
    yeniden istek gönderebilir."""
    if viewer is None:
        return None
    status = db.scalar(
        select(MembershipRequest.status)
        .where(MembershipRequest.club_id == club.id, MembershipRequest.user_id == viewer.id)
        .order_by(MembershipRequest.created_at.desc())
        .limit(1)
    )
    if status == RequestStatus.ACCEPTED.value and viewer_role(db, club, viewer) == "none":
        return None
    return status


# ───────── kilit ve yetki ─────────


def _lock_club(db: Session, club_id: uuid.UUID) -> Club | None:
    return db.scalar(
        select(Club)
        .where(Club.id == club_id)
        .with_for_update(of=Club, key_share=True)
        .execution_options(populate_existing=True)
    )


def lock_clubs_of(db: Session, user_id: uuid.UUID) -> None:
    """Hesap silme: kullanıcının üyesi olduğu, üyelik isteği gönderdiği veya başvurduğu kulüpleri
    aynı sırayla kilitler."""
    club_ids = db.scalars(
        select(Club.id)
        .where(
            or_(
                Club.requested_by_id == user_id,
                Club.id.in_(select(ClubMember.club_id).where(ClubMember.user_id == user_id)),
                Club.id.in_(
                    select(MembershipRequest.club_id).where(MembershipRequest.user_id == user_id)
                ),
            )
        )
        .order_by(Club.id)
    ).all()
    for club_id in club_ids:
        _lock_club(db, club_id)


def _member(db: Session, club_id: uuid.UUID, user_id: uuid.UUID) -> ClubMember | None:
    return db.scalar(
        select(ClubMember)
        .where(ClubMember.club_id == club_id, ClubMember.user_id == user_id)
        .execution_options(populate_existing=True)
    )


def admin_count(db: Session, club_id: uuid.UUID) -> int:
    return db.scalar(
        select(func.count())
        .select_from(ClubMember)
        .where(ClubMember.club_id == club_id, ClubMember.role == ClubRole.ADMIN.value)
    )


def _require_admin(db: Session, club: Club, user: User) -> None:
    member = _member(db, club.id, user.id)
    if member is None or member.role != ClubRole.ADMIN.value:
        raise ApiError(
            403, "FORBIDDEN", "Not allowed", "Only administrators of the club can do this."
        )


def _active_club(db: Session, club_id: uuid.UUID, user: User, *, lock: bool = False) -> Club:
    """Üyelik işlemleri yalnızca aktif kulüpte yapılır; görünmeyen kulüp 404'tür."""
    club = _lock_club(db, club_id) if lock else db.get(Club, club_id)
    if club is None or not can_view(club, user):
        raise _not_found()
    if club.status != ClubStatus.ACTIVE.value:
        raise ApiError(
            409, "INVALID_REQUEST_STATE", "Club not active", "This club has not been approved."
        )
    return club


def check_can_publish(db: Session, club_id: uuid.UUID, user: User, *, lock: bool = False) -> None:
    """FR-16.1, US-14-S2: kulüp adına yalnızca yöneticisi etkinlik yayımlar. `lock`: üye satırı
    işlem bitene kadar paylaşımlı kilitlenir, o sırada yöneticilik kaldırılamaz."""
    club = db.get(Club, club_id, populate_existing=True)
    if club is None or club.status != ClubStatus.ACTIVE.value:
        raise field_error("clubId", "unknown_club", "This club does not exist.")
    query = select(ClubMember.role).where(
        ClubMember.club_id == club_id, ClubMember.user_id == user.id
    )
    if db.scalar(query.with_for_update(read=True) if lock else query) != ClubRole.ADMIN.value:
        raise ApiError(
            403,
            "FORBIDDEN",
            "Not allowed",
            "Only administrators of the club can publish its official events.",
        )


# ───────── kulüp listesi (FR-17) ─────────


def list_active(
    db: Session, q: str | None, university_id: uuid.UUID | None, page: int, page_size: int
) -> tuple[list[Club], int]:
    conditions = [Club.status == ClubStatus.ACTIVE.value]
    key = normalize(q) if q else ""
    if key:
        conditions.append(Club.name_key.contains(key, autoescape=True))
    if university_id is not None:
        conditions.append(Club.university_id == university_id)
    total = db.scalar(select(func.count()).select_from(Club).where(*conditions))
    clubs = db.scalars(
        select(Club)
        .where(*conditions)
        .order_by(Club.name_key, Club.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(clubs), total


def clubs_of(
    db: Session, user: User, role: ClubRole | None, page: int, page_size: int
) -> tuple[list[Club], int]:
    """Kullanıcının üyesi ya da yöneticisi olduğu aktif kulüpler, ada göre (#32: resmi etkinlik
    formunda yöneticisi olunan kulüpler). `role` verilirse yalnızca o roldekiler."""
    conditions = [
        Club.status == ClubStatus.ACTIVE.value,
        ClubMember.user_id == user.id,
    ]
    if role is not None:
        conditions.append(ClubMember.role == role.value)
    joined = select(Club).join(ClubMember, ClubMember.club_id == Club.id).where(*conditions)
    total = db.scalar(select(func.count()).select_from(joined.subquery()))
    clubs = db.scalars(
        joined.order_by(Club.name_key, Club.id).offset((page - 1) * page_size).limit(page_size)
    )
    return list(clubs), total


# ───────── üyelik istekleri (FR-17.2, FR-15.1, US-34-S2, US-14-S1) ─────────


def request_membership(
    db: Session, club_id: uuid.UUID, user: User, message: str | None
) -> MembershipRequest:
    # Hesap silme ile aynı anda gelen istek: kullanıcı satırı kilitlenip tazelenir (FR-06.1).
    db.refresh(user, with_for_update={"of": User, "key_share": True})
    if user.is_deleted:
        raise unauthenticated()
    club = _active_club(db, club_id, user, lock=True)
    if _member(db, club.id, user.id) is not None:
        raise ApiError(
            409, "ALREADY_MEMBER", "Already a member", "You are already a member of this club."
        )
    pending = db.scalar(
        select(MembershipRequest.id).where(
            MembershipRequest.club_id == club.id,
            MembershipRequest.user_id == user.id,
            MembershipRequest.status == RequestStatus.PENDING.value,
        )
    )
    if pending is not None:
        raise ApiError(
            409,
            "MEMBERSHIP_ALREADY_REQUESTED",
            "Already requested",
            "You have already requested membership. Wait for the club's answer.",
        )
    request = MembershipRequest(
        id=uuid.uuid4(),
        club_id=club.id,
        user_id=user.id,
        message=message,
        status=RequestStatus.PENDING.value,
        created_at=clock.now(),
    )
    db.add(request)
    admins = db.scalars(
        select(ClubMember.user_id)
        .where(ClubMember.club_id == club.id, ClubMember.role == ClubRole.ADMIN.value)
        .order_by(ClubMember.user_id)
    ).all()
    notices.membership_requested(db, club.id, club.name, list(admins), user.id)
    db.commit()
    db.refresh(request)
    return request


def membership_requests(
    db: Session,
    club_id: uuid.UUID,
    user: User,
    status: RequestStatus | None,
    page: int,
    page_size: int,
) -> tuple[list[MembershipRequest], int]:
    """Yalnızca yöneticiler; en eski önce."""
    club = _active_club(db, club_id, user)
    _require_admin(db, club, user)
    conditions = [MembershipRequest.club_id == club.id]
    if status is not None:
        conditions.append(MembershipRequest.status == status.value)
    total = db.scalar(select(func.count()).select_from(MembershipRequest).where(*conditions))
    items = db.scalars(
        select(MembershipRequest)
        .where(*conditions)
        .order_by(MembershipRequest.created_at, MembershipRequest.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(items), total


def decide_membership(
    db: Session, club_id: uuid.UUID, request_id: uuid.UUID, user: User, *, accept: bool
) -> MembershipRequest:
    club = _active_club(db, club_id, user, lock=True)
    _require_admin(db, club, user)
    request = db.scalar(
        select(MembershipRequest)
        .where(MembershipRequest.id == request_id, MembershipRequest.club_id == club.id)
        .execution_options(populate_existing=True)
    )
    if request is None:
        raise ApiError(404, "NOT_FOUND", "Not found", "This membership request does not exist.")
    if request.status != RequestStatus.PENDING.value:
        raise ApiError(
            409,
            "INVALID_REQUEST_STATE",
            "Already decided",
            f"This membership request has already been decided (status: {request.status}).",
        )
    now = clock.now()
    request.status = (RequestStatus.ACCEPTED if accept else RequestStatus.REJECTED).value
    request.decided_at = now
    if accept:
        db.add(
            ClubMember(
                club_id=club.id,
                user_id=request.user_id,
                role=ClubRole.MEMBER.value,
                created_at=now,
            )
        )
    db.commit()
    db.refresh(request)
    return request


# ───────── üyeler ve yöneticiler (FR-15.2 – FR-15.5, US-14) ─────────


def members(
    db: Session, club_id: uuid.UUID, user: User, page: int, page_size: int
) -> tuple[list[ClubMember], int]:
    """Önce yöneticiler, sonra katılma tarihine göre."""
    club = _active_club(db, club_id, user)
    admins_first = case((ClubMember.role == ClubRole.ADMIN.value, 0), else_=1)
    items = db.scalars(
        select(ClubMember)
        .where(ClubMember.club_id == club.id)
        .order_by(admins_first, ClubMember.created_at, ClubMember.user_id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(items), member_count(db, club)


NEEDS_ADMIN = "A club needs at least one administrator. Appoint another administrator first."


def _check_not_last_admin(db: Session, member: ClubMember) -> None:
    if member.role == ClubRole.ADMIN.value and admin_count(db, member.club_id) == 1:
        raise ApiError(409, "LAST_ADMIN", "Last administrator", NEEDS_ADMIN)


def _check_can_be_admin(db: Session, club: Club, member: ClubMember) -> None:
    """UT-05, FR-14.1 (#110): yönetici, kulübün üniversitesinde doğrulanmış öğrencidir."""
    verified_at = db.scalar(select(User.verified_university_id).where(User.id == member.user_id))
    if verified_at != club.university_id:
        raise ApiError(
            409,
            "NOT_VERIFIED_STUDENT",
            "Verification required",
            "Only verified students of the club's university can be administrators.",
        )


def _member_or_404(db: Session, club: Club, user_id: uuid.UUID) -> ClubMember:
    member = _member(db, club.id, user_id)
    if member is None:
        raise ApiError(404, "NOT_FOUND", "Not found", "This user is not a member of the club.")
    return member


def set_role(
    db: Session, club_id: uuid.UUID, user: User, member_id: uuid.UUID, role: ClubRole
) -> ClubMember:
    club = _active_club(db, club_id, user, lock=True)
    _require_admin(db, club, user)
    member = _member_or_404(db, club, member_id)
    if role is ClubRole.MEMBER:
        _check_not_last_admin(db, member)
    elif member.role != ClubRole.ADMIN.value:
        _check_can_be_admin(db, club, member)
    member.role = role.value
    db.commit()
    db.refresh(member)
    return member


def _drop(db: Session, club: Club, member: ClubMember) -> None:
    _check_not_last_admin(db, member)
    # Sıra: önce ilanlar kilitlenir, sonra üyelik silinir (bkz. withdraw_from_club_events).
    participation_service.withdraw_from_club_events(db, club.id, member.user_id, clock.now())
    db.delete(member)
    db.commit()


def remove_member(db: Session, club_id: uuid.UUID, user: User, member_id: uuid.UUID) -> None:
    club = _active_club(db, club_id, user, lock=True)
    _require_admin(db, club, user)
    _drop(db, club, _member_or_404(db, club, member_id))


def leave(db: Session, club_id: uuid.UUID, user: User) -> None:
    club = _active_club(db, club_id, user, lock=True)
    member = _member(db, club.id, user.id)
    if member is None:
        raise ApiError(409, "NOT_A_MEMBER", "Not a member", "You are not a member of this club.")
    _drop(db, club, member)
