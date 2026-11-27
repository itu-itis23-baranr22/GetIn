"""Tanınan üniversiteler (FR-07, FR-09) ve moderatörün alan adı listesi (FR-52, US-41)."""

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.core.database import get_db
from app.models.university import UniversityDomain
from app.models.user import UserRole
from app.repositories import verification as repo
from app.schemas.verification import (
    UniversityDomainCreate,
    UniversityDomainList,
    UniversityDomainOut,
    UniversityList,
    UniversityOut,
    UniversityRef,
)
from app.services import verification_service

router = APIRouter(tags=["reference"])
moderation_router = APIRouter(
    prefix="/moderation/university-domains",
    tags=["moderation"],
    dependencies=[Depends(require_role(UserRole.MODERATOR))],
)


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
def list_domains(db: Session = Depends(get_db)) -> UniversityDomainList:
    return UniversityDomainList(items=[_domain_out(d) for d in repo.list_domains(db)])


@moderation_router.post("", response_model=UniversityDomainOut, status_code=status.HTTP_201_CREATED)
def add_domain(data: UniversityDomainCreate, db: Session = Depends(get_db)) -> UniversityDomainOut:
    """US-41-S1. Moderatör işlem kaydı (NFR-20) moderasyon API'siyle (#51) eklenecek."""
    record = verification_service.add_domain(
        db, data.domain, data.university_id, data.university_name
    )
    return _domain_out(record)


@moderation_router.delete("/{domain_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_domain(domain_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    """US-41-S2: bu alan adıyla yeni doğrulama istekleri reddedilir."""
    verification_service.remove_domain(db, domain_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
