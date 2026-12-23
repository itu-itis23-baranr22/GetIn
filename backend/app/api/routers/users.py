"""Kullanıcı uç noktaları: kendi profilim ve profil düzenleme (US-04), herkese açık profil
(US-05), okul e-postası doğrulama (#29), hesap silme (US-06) ve engelleme (US-40, #49)."""

import uuid
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.api.club_views import club_out
from app.api.deps import (
    CurrentSession,
    get_current_session,
    get_current_user,
    get_email_sender,
    get_moderation_service,
)
from app.api.user_views import user_summary
from app.core.database import get_db
from app.core.errors import validation_failed
from app.models.club import ClubRole
from app.models.user import User
from app.moderation import ModerationService
from app.schemas.club import ClubPage
from app.schemas.listing import UserSummaryPage
from app.schemas.user import (
    CurrentUser,
    DeleteAccountRequest,
    PublicProfile,
    StudentVerificationPending,
    UpdateProfileRequest,
)
from app.schemas.verification import StudentVerificationRequest
from app.services import (
    account_service,
    club_service,
    photo_service,
    profile_service,
    trust_service,
    verification_service,
)
from app.services.email import EmailSender, send_safely

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=CurrentUser)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> CurrentUser:
    return CurrentUser.from_user(
        user,
        pending=verification_service.pending_for(db, user),
        trust=trust_service.trust_of(db, user),
    )


@router.patch("/me", response_model=CurrentUser)
def update_me(
    data: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    moderation: ModerationService = Depends(get_moderation_service),
) -> CurrentUser:
    """Yalnızca gönderilen alanlar değişir; `interests` listenin tamamını değiştirir. Değişen bio
    moderasyondan geçer; işaretlenirse `bioStatus` `under_review` olur (FR-04, FR-44, FR-45)."""
    user = profile_service.update_profile(db, user, data, moderation)
    return CurrentUser.from_user(
        user,
        pending=verification_service.pending_for(db, user),
        trust=trust_service.trust_of(db, user),
    )


@router.post(
    "/me/student-verification",
    response_model=StudentVerificationPending,
    status_code=status.HTTP_202_ACCEPTED,
)
def request_student_verification(
    data: StudentVerificationRequest,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    sender: EmailSender = Depends(get_email_sender),
) -> StudentVerificationPending:
    """Tanınan bir üniversite adresine 24 saat geçerli doğrulama linki gönderir (FR-07, FR-56)."""
    request, message = verification_service.request_verification(db, user, data.email)
    background.add_task(send_safely, sender, message)
    return StudentVerificationPending(email=data.email, expires_at=request.expires_at)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    data: DeleteAccountRequest,
    session: CurrentSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> Response:
    """Hesabı şifreyle onaylayarak siler (FR-06). Yanlış şifrede 422; sonrasında hiçbir token
    geçerli değildir ve aynı adresle giriş yapılamaz."""
    account_service.delete_account(db, session.user, data.password, session.claims)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Dosyaya ek olarak multipart sınırları ve başlıklar için pay; gövde bundan uzunsa okunmaz.
PHOTO_BODY_LIMIT = photo_service.MAX_BYTES + 64 * 1024
PHOTO_REQUEST_BODY = {
    "required": True,
    "content": {
        "multipart/form-data": {
            "schema": {
                "type": "object",
                "required": ["file"],
                "properties": {"file": {"type": "string", "format": "binary"}},
            }
        }
    },
}


async def _limited(request: Request) -> AsyncGenerator[bytes, None]:
    """İstek gövdesi; PHOTO_BODY_LIMIT aşılınca okumayı keser (422)."""
    received = 0
    async for chunk in request.stream():
        received += len(chunk)
        if received > PHOTO_BODY_LIMIT:
            raise validation_failed(photo_service.FIELD, photo_service.TOO_LARGE)
        yield chunk


async def _uploaded_file(request: Request) -> bytes:
    """multipart/form-data gövdesindeki "file" alanı. Gövde, Content-Length'e ya da gerçekten
    okunan bayt sayısına göre sınırı aşarsa daha fazlası okunmadan 422 döner."""
    length = request.headers.get("content-length")
    if length is not None and length.isdigit() and int(length) > PHOTO_BODY_LIMIT:
        raise validation_failed(photo_service.FIELD, photo_service.TOO_LARGE)
    if not request.headers.get("content-type", "").startswith("multipart/form-data"):
        raise validation_failed(photo_service.FIELD, "Send the photo as multipart/form-data.")
    parser = MultiPartParser(request.headers, _limited(request), max_files=1, max_fields=5)
    try:
        form = await parser.parse()
    except MultiPartException as exc:
        raise validation_failed(photo_service.FIELD, "The upload could not be read.") from exc
    try:
        upload = form.get(photo_service.FIELD)
        if not isinstance(upload, UploadFile):
            raise validation_failed(photo_service.FIELD, "Choose a photo to upload.")
        return await upload.read()
    finally:
        await form.close()


@router.put(
    "/me/photo", response_model=CurrentUser, openapi_extra={"requestBody": PHOTO_REQUEST_BODY}
)
async def upload_photo(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CurrentUser:
    """Profil fotoğrafını yükler veya değiştirir (#167): JPEG veya PNG, en fazla 5 MB. Resim
    256x256 kare JPEG'e çevrilir; EXIF dahil tüm metadata atılır."""
    raw = await _uploaded_file(request)

    def save() -> CurrentUser:
        updated = photo_service.save(db, user, raw)
        return CurrentUser.from_user(
            updated,
            pending=verification_service.pending_for(db, updated),
            trust=trust_service.trust_of(db, updated),
        )

    return await run_in_threadpool(save)


@router.delete("/me/photo", status_code=status.HTTP_204_NO_CONTENT)
def delete_photo(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    """Yüklenmiş fotoğrafı (ve eski usul photoUrl'yi) siler; photoUrl null olur. Idempotent."""
    photo_service.remove(db, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me/blocks", response_model=UserSummaryPage)
def list_blocked_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserSummaryPage:
    """Engellediğim kullanıcılar, en son engellenen önce (FR-38)."""
    blocked, total = trust_service.my_blocks(db, user, page, page_size)
    return UserSummaryPage(
        page=page,
        page_size=page_size,
        total_items=total,
        items=[user_summary(person) for person in blocked],
    )


@router.get("/me/clubs", response_model=ClubPage)
def list_my_clubs(
    role: ClubRole | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClubPage:
    """Üyesi ya da yöneticisi olduğum aktif kulüpler, ada göre; `role=admin` resmi etkinlik
    açabileceklerimi verir (FR-16, #32)."""
    clubs, total = club_service.clubs_of(db, user, role, page, page_size)
    return ClubPage(
        page=page,
        page_size=page_size,
        total_items=total,
        items=[club_out(db, club, user) for club in clubs],
    )


# /me yollarından sonra kalmalı: önce tanımlanırsa "me" kullanıcı kimliği gibi okunur.
@router.get("/{userId}", response_model=PublicProfile)
def get_public_profile(
    user_id: Annotated[uuid.UUID, Path(alias="userId")],
    viewer: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PublicProfile:
    """Herkese açık profil; giriş yapmamış ziyaretçiler profil göremez (FR-53). Silinmiş
    hesaplar yok sayılır (404). Güven puanı ve "Often cancels" rozeti (FR-35, FR-54)."""
    profile = profile_service.get_public_profile(db, user_id)
    return PublicProfile.from_user(
        profile,
        trust=trust_service.trust_of(db, profile),
        is_blocked_by_me=trust_service.blocked_by(db, viewer.id, profile.id),
    )


@router.get(
    "/{userId}/photo",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}}, "description": "The profile photo."}},
)
def get_photo(
    user_id: Annotated[uuid.UUID, Path(alias="userId")],
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Profil fotoğrafı (#167). Oturum gerekmez: <img> etiketleri token gönderemez. Adres sha256
    ile sürümlendiği için bir gün önbelleğe alınabilir; ETag ile koşullu istek 304 alır."""
    photo = photo_service.public_photo(db, user_id)
    headers = {"Cache-Control": "public, max-age=86400", "ETag": f'"{photo.sha256}"'}
    if headers["ETag"] in {
        tag.strip() for tag in request.headers.get("if-none-match", "").split(",")
    }:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(content=photo.data, media_type=photo.content_type, headers=headers)


@router.put("/{userId}/block", status_code=status.HTTP_204_NO_CONTENT)
def block_user(
    user_id: Annotated[uuid.UUID, Path(alias="userId")],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Idempotent (FR-38). Engellenen, engelleyenin ilanlarını keşifte görmez; iki taraf da
    diğerinin etkinliğine yeni istek gönderemez. Ortak katılımlar kalır (FR-38.3)."""
    trust_service.block(db, user, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{userId}/block", status_code=status.HTTP_204_NO_CONTENT)
def unblock_user(
    user_id: Annotated[uuid.UUID, Path(alias="userId")],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Idempotent (FR-38)."""
    trust_service.unblock(db, user, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
