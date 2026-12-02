"""ORM kulübünü, bakan kullanıcıya göre Club yanıtına ya da ilanlardaki rozete çevirir."""

import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.club import Club
from app.models.user import User
from app.schemas.club import ClubOut, ClubViewer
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
        viewer=ClubViewer(role=club_service.viewer_role(db, club, viewer)),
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
