"""ORM kulübünü, bakan kullanıcıya göre Club yanıtına ya da ilanlardaki rozete çevirir."""

import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.participation_views import user_summary
from app.models.club import Club, ClubMember, MembershipRequest
from app.models.user import User
from app.schemas.club import ClubMemberOut, ClubOut, ClubViewer, MembershipRequestOut
from app.schemas.listing import ClubBadge, UniversityRef
from app.services import club_service


def club_out(db: Session, club: Club, viewer: User | None) -> ClubOut:
    return ClubOut(
        id=club.id,
        name=club.name,
        university=UniversityRef(id=club.university.id, name=club.university.name),
        description=club.description,
        logo_url=club.logo_url,
        member_count=club_service.member_count(db, club),
        status=club.status,
        created_at=club.created_at,
        viewer=ClubViewer(
            role=club_service.viewer_role(db, club, viewer),
            membership_request_status=club_service.viewer_request_status(db, club, viewer),
        ),
    )


def member_out(member: ClubMember) -> ClubMemberOut:
    return ClubMemberOut(
        user=user_summary(member.user), role=member.role, joined_at=member.created_at
    )


def membership_request_out(request: MembershipRequest) -> MembershipRequestOut:
    return MembershipRequestOut(
        id=request.id,
        club_id=request.club_id,
        user=user_summary(request.user),
        message=request.message,
        status=request.status,
        created_at=request.created_at,
        decided_at=request.decided_at,
    )


def club_badges(db: Session, club_ids: Iterable[uuid.UUID | None]) -> dict[uuid.UUID, ClubBadge]:
    """İlan özetlerindeki kulüp rozetleri (FR-16), tek sorguyla."""
    wanted = {club_id for club_id in club_ids if club_id is not None}
    if not wanted:
        return {}
    return {
        club.id: ClubBadge(id=club.id, name=club.name, logo_url=club.logo_url)
        for club in db.scalars(select(Club).where(Club.id.in_(wanted)))
    }
