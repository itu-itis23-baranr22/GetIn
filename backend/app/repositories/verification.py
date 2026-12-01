"""Doğrulama, şifre sıfırlama, yasaklı adres ve üniversite alan adı sorguları."""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.university import University, UniversityDomain
from app.models.user import User
from app.models.verification import BannedEmail, PasswordResetToken, StudentVerificationRequest

# ───────── üniversiteler ─────────


def list_universities(db: Session) -> list[University]:
    return list(db.scalars(select(University).order_by(University.name)))


def get_university_by_name(db: Session, name: str) -> University | None:
    return db.scalar(select(University).where(University.name == name))


def list_domains(db: Session) -> list[UniversityDomain]:
    return list(db.scalars(select(UniversityDomain).order_by(UniversityDomain.domain)))


def get_domain(db: Session, domain_id: uuid.UUID) -> UniversityDomain | None:
    return db.get(UniversityDomain, domain_id)


def get_domain_by_name(db: Session, domain: str) -> UniversityDomain | None:
    return db.scalar(select(UniversityDomain).where(UniversityDomain.domain == domain))


def find_domain_for_email(db: Session, normalized_email: str) -> UniversityDomain | None:
    """Adresin alan adı veya üst alan adlarından listede olan en uzunu.

    ogr.itu.edu.tr → önce ogr.itu.edu.tr, sonra itu.edu.tr aranır.
    """
    host = normalized_email.rpartition("@")[2]
    labels = host.split(".")
    candidates = [".".join(labels[i:]) for i in range(len(labels) - 1)]
    if not candidates:
        return None
    matches = db.scalars(select(UniversityDomain).where(UniversityDomain.domain.in_(candidates)))
    return max(matches, key=lambda d: len(d.domain), default=None)


# ───────── okul e-postası doğrulama ─────────


def user_with_student_email(db: Session, email_hash: str) -> User | None:
    return db.scalar(select(User).where(User.student_email_hash == email_hash))


def delete_open_verification_requests(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        delete(StudentVerificationRequest).where(
            StudentVerificationRequest.user_id == user_id,
            StudentVerificationRequest.used_at.is_(None),
        )
    )


def get_verification_request(db: Session, token_hash: str) -> StudentVerificationRequest | None:
    return db.scalar(
        select(StudentVerificationRequest).where(
            StudentVerificationRequest.token_hash == token_hash
        )
    )


def pending_verification(
    db: Session, user_id: uuid.UUID, now: datetime
) -> StudentVerificationRequest | None:
    return db.scalar(
        select(StudentVerificationRequest)
        .where(
            StudentVerificationRequest.user_id == user_id,
            StudentVerificationRequest.used_at.is_(None),
            StudentVerificationRequest.expires_at > now,
        )
        .order_by(StudentVerificationRequest.created_at.desc())
        .limit(1)
    )


# ───────── şifre sıfırlama ─────────


def delete_open_reset_tokens(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        delete(PasswordResetToken).where(
            PasswordResetToken.user_id == user_id, PasswordResetToken.used_at.is_(None)
        )
    )


def latest_reset_token_time(db: Session, user_id: uuid.UUID) -> datetime | None:
    return db.scalar(
        select(func.max(PasswordResetToken.created_at)).where(PasswordResetToken.user_id == user_id)
    )


def get_reset_token(db: Session, token_hash: str) -> PasswordResetToken | None:
    return db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))


# ───────── yasaklı adresler ─────────


def is_banned(db: Session, email_hash: str) -> bool:
    return db.get(BannedEmail, email_hash) is not None


def add_banned(db: Session, email_hash: str, now: datetime) -> None:
    if db.get(BannedEmail, email_hash) is None:
        db.add(BannedEmail(email_hash=email_hash, banned_at=now))


def delete_all_for_user(db: Session, user_id: uuid.UUID) -> None:
    """Hesap silme (FR-06.1): kullanıcının doğrulama istekleri (düz metin okul adresi dahil)
    ve şifre sıfırlama token'ları."""
    db.execute(
        delete(StudentVerificationRequest).where(StudentVerificationRequest.user_id == user_id)
    )
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user_id))
