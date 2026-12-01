"""Okul e-postası doğrulama ve üniversite alan adları (WBS-5.1, #29; FR-07, FR-08, FR-52, FR-56).

Akış: kullanıcı okul adresini girer → adrese 24 saat geçerli link gider → link açılınca
(giriş yapmadan da) kullanıcı o üniversitenin doğrulanmış öğrencisi olur.
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError
from app.core.security import email_fingerprint, hash_link_token, new_link_token
from app.models.university import University, UniversityDomain
from app.models.user import User
from app.models.verification import StudentVerificationRequest
from app.repositories import users
from app.repositories import verification as repo
from app.services import bans
from app.services.email import EmailMessage, student_verification_email

# US-07-S3: link 24 saat geçerli.
VERIFICATION_LINK_TTL = timedelta(hours=24)

UNRECOGNISED_DOMAIN_MESSAGE = "This is not a recognised university email address"


def _already_used() -> ApiError:
    return ApiError(
        409,
        "STUDENT_EMAIL_ALREADY_USED",
        "University address already used",
        "This university email address is already verified for another account.",
    )


def _invalid_link() -> ApiError:
    return ApiError(
        400,
        "VERIFICATION_TOKEN_INVALID",
        "Link invalid",
        "This link has expired or was already used. Request a new one.",
    )


def _check_address_is_free(db: Session, user: User, email_hash: str) -> None:
    """FR-56: yasaklı adres ve başka hesapta doğrulanmış adres kullanılamaz."""
    if repo.is_banned(db, email_hash):
        raise bans.email_banned_error()
    owner = repo.user_with_student_email(db, email_hash)
    if owner is not None and owner.id != user.id:
        raise _already_used()


def request_verification(
    db: Session, user: User, email: str
) -> tuple[StudentVerificationRequest, EmailMessage]:
    """FR-07: okul adresine doğrulama linki gönderir (US-07-S1, S2; US-44-S2, S3)."""
    if user.verified_university_id is not None:
        raise ApiError(
            409, "ALREADY_EXISTS", "Already verified", "Your account is already verified."
        )
    domain = repo.find_domain_for_email(db, email)
    if domain is None:
        raise ApiError(
            422, "UNRECOGNISED_DOMAIN", "University not recognised", UNRECOGNISED_DOMAIN_MESSAGE
        )
    email_hash = email_fingerprint(email)
    _check_address_is_free(db, user, email_hash)

    now = clock.now()
    # Eski linkler geçersiz olur; bekleyen adres yalnızca son istekte tutulur.
    repo.delete_open_verification_requests(db, user.id)
    token, token_hash = new_link_token()
    request = StudentVerificationRequest(
        id=uuid.uuid4(),
        user_id=user.id,
        university_id=domain.university_id,
        email=email,
        email_hash=email_hash,
        token_hash=token_hash,
        expires_at=now + VERIFICATION_LINK_TTL,
        created_at=now,
    )
    db.add(request)
    db.commit()
    # E-posta yanıttan sonra gönderilir (BackgroundTasks); yavaş sağlayıcı isteği bekletmez.
    return request, student_verification_email(email, domain.university.name, token)


def confirm_verification(db: Session, token: str) -> User:
    """FR-07, FR-08: linkteki token geçerliyse kullanıcı doğrulanmış öğrenci olur (US-07-S3)."""
    now = clock.now()
    request = repo.get_verification_request(db, hash_link_token(token))
    if request is None or request.used_at is not None or request.expires_at <= now:
        raise _invalid_link()
    user = users.get_by_id(db, request.user_id)
    if user is None:
        raise _invalid_link()
    # Link gönderildikten sonra adres yasaklanmış veya başka hesapta doğrulanmış olabilir.
    _check_address_is_free(db, user, request.email_hash)

    user.verified_university_id = request.university_id
    user.student_email_hash = request.email_hash
    user.verified_at = now
    request.used_at = now
    request.email = None  # Doğrulandıktan sonra adresin kendisi saklanmaz.
    try:
        db.commit()
    except IntegrityError as exc:  # Aynı adres iki hesapta aynı anda doğrulanırsa.
        db.rollback()
        raise _already_used() from exc
    db.refresh(user)
    return user


def pending_for(db: Session, user: User) -> tuple[str, datetime] | None:
    request = repo.pending_verification(db, user.id, clock.now())
    if request is None or request.email is None:
        return None
    return request.email, request.expires_at


# ───────── üniversite alan adları (moderatör, FR-52, US-41) ─────────


def add_domain(
    db: Session, domain: str, university_id: uuid.UUID | None, university_name: str | None
) -> UniversityDomain:
    if repo.get_domain_by_name(db, domain) is not None:
        raise ApiError(
            409,
            "ALREADY_EXISTS",
            "Domain already listed",
            f"{domain} is already a recognised university domain.",
        )
    if university_id is not None:
        university = db.get(University, university_id)
        if university is None:
            raise ApiError(404, "NOT_FOUND", "Not found", "This university does not exist.")
    else:
        university = repo.get_university_by_name(db, university_name) or University(
            id=uuid.uuid4(), name=university_name
        )
    record = UniversityDomain(id=uuid.uuid4(), domain=domain, university=university)
    db.add(record)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(
            409,
            "ALREADY_EXISTS",
            "Domain already listed",
            f"{domain} is already a recognised university domain.",
        ) from exc
    db.refresh(record)
    return record


def remove_domain(db: Session, domain_id: uuid.UUID) -> None:
    """US-41-S2: yeni doğrulama istekleri reddedilir; doğrulanmış öğrenciler rozetini korur."""
    record = repo.get_domain(db, domain_id)
    if record is None:
        raise ApiError(404, "NOT_FOUND", "Not found", "This domain is not on the list.")
    db.delete(record)
    db.commit()
