"""Tanınan üniversiteler (FR-07, FR-09) ve moderatörün alan adı listesi (FR-52, US-41)."""

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.core.database import get_db
from app.models.university import UniversityDomain
from app.models.user import User, UserRole
from app.repositories import verification as repo
from app.schemas.verification import (
    UniversityDomainCreate,
    UniversityDomainList,
    UniversityDomainOut,
    UniversityList,
    UniversityOut,
    UniversityRef,
)
from app.services import moderation_admin, verification_service

router = APIRouter(tags=["reference"])
moderation_router = APIRouter(prefix="/moderation/university-domains", tags=["moderation"])
moderator_only = require_role(UserRole.MODERATOR)


@router.get("/universities", response_model=UniversityList)
def list_universities(db: Session = Depends(get_db)) -> UniversityList:
    return UniversityList(
        items=[
            UniversityOut(id=u.id, name=u.name, domains=[d.domain for d in u.domains])
            for u in repo.list_universities(db)
        ]
    )


def _domain_out(record: UniversityDomain) -> UniversityDomainOut:
    return UniversityDomainOut(
        id=record.id,
        domain=record.domain,
        university=UniversityRef(id=record.university.id, name=record.university.name),
    )


@moderation_router.get("", response_model=UniversityDomainList)
def list_domains(
    _moderator: User = Depends(moderator_only), db: Session = Depends(get_db)
) -> UniversityDomainList:
    return UniversityDomainList(items=[_domain_out(d) for d in repo.list_domains(db)])


@moderation_router.post("", response_model=UniversityDomainOut, status_code=status.HTTP_201_CREATED)
def add_domain(
    data: UniversityDomainCreate,
    moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> UniversityDomainOut:
    """US-41-S1; işlem kaydına yazılır (NFR-20)."""
    record = verification_service.add_domain(
        db, data.domain, data.university_id, data.university_name
    )
    moderation_admin.record_action(db, moderator, "domain_add", "domain", record.id, record.domain)
    db.commit()
    return _domain_out(record)


@moderation_router.delete("/{domain_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_domain(
    domain_id: uuid.UUID,
    moderator: User = Depends(moderator_only),
    db: Session = Depends(get_db),
) -> Response:
    """US-41-S2: bu alan adıyla yeni doğrulama istekleri reddedilir; işlem kaydına yazılır."""
    record = repo.get_domain(db, domain_id)
    verification_service.remove_domain(db, domain_id)
    moderation_admin.record_action(
        db, moderator, "domain_remove", "domain", domain_id, record.domain if record else None
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
