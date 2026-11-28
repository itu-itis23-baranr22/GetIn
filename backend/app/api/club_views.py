"""ORM kulübünü, bakan kullanıcıya göre Club yanıtına çevirir."""

from sqlalchemy.orm import Session

from app.models.club import Club
from app.models.user import User
from app.schemas.club import ClubOut, ClubViewer
from app.schemas.listing import UniversityRef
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
