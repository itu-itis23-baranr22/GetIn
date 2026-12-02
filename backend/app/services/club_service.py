"""Kulüp başvurusu ve görünürlüğü (FR-14.1, FR-14.2, US-13; moderatör kararı FR-51).

* Yalnızca doğrulanmış öğrenci, doğrulandığı üniversite için kulüp başvurusu yapabilir.
* Başvuru `pending` kulüp olarak kaydedilir ve aynı işlemde moderasyon kuyruğuna girer (FR-48).
* Onay bekleyen veya reddedilen kulüp yalnızca başvurana ve moderatörlere görünür.

Moderatör kararı moderation_admin.decide_club_request'te; üyelik ve resmi etkinlikler #40'ta.
"""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError, field_error
from app.models.club import Club, ClubMember, ClubStatus
from app.models.moderation import ModerationCaseRecord
from app.models.university import University
from app.models.user import User, UserRole
from app.moderation.text import normalize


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
    """Hesap silme (FR-06.1): kullanıcının kulüp üyelikleri silinir; onay bekleyen kulüp
    başvuruları reddedilmiş sayılır ve kuyruktan çıkar. Commit çağırana aittir."""
    db.execute(delete(ClubMember).where(ClubMember.user_id == user_id))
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
        for case in cases:
            case.status = "resolved"
            case.decision = "reject"
            case.decision_reason = REQUESTER_DELETED_REASON
            case.decided_at = now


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
