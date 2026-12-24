"""Profil fotoğrafı yükleme (#167).

Yüklenen dosyanın türüne (uzantı, Content-Type) güvenilmez: Pillow resmi açabiliyor ve biçimi
JPEG veya PNG ise kabul edilir. Sonra EXIF yönü uygulanır, ortadan kare kırpılır, 256x256'ya
küçültülür ve metadata'sız JPEG olarak kaydedilir (konum gibi EXIF bilgileri saklanmaz).
Resimler veritabanında tutulur (`user_photos`); photoUrl yüklenen resmin sha256'sıyla sürümlenir.
"""

import hashlib
import io
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.errors import ApiError, validation_failed
from app.models.user import User, UserPhoto
from app.repositories import users

MAX_BYTES = 5 * 1024 * 1024
# Çok büyük piksel sayılı (sıkıştırma bombası) resimler açılmadan reddedilir.
MAX_PIXELS = 40_000_000
SIZE = 256
JPEG_QUALITY = 85
ACCEPTED_FORMATS = ("JPEG", "PNG")
CONTENT_TYPE = "image/jpeg"
# main.py'deki API_PREFIX (main bu modülü dolaylı olarak içe aktardığı için kopyalandı).
API_PREFIX = "/api/v1"

FIELD = "file"
NOT_AN_IMAGE = "Upload a JPEG or PNG image."
TOO_LARGE = f"The photo can be at most {MAX_BYTES // (1024 * 1024)} MB."


def photo_url(user: User) -> str | None:
    """Profil yanıtlarındaki photoUrl: yüklenmiş fotoğraf varsa onun sürümlü adresi, yoksa
    eski usulle girilmiş adres (geçiş dönemi)."""
    if user.photo is not None:
        base = get_settings().public_api_url
        return f"{base}{API_PREFIX}/users/{user.id}/photo?v={user.photo.sha256[:12]}"
    return user.photo_url


def normalize(raw: bytes) -> bytes:
    """Gelen dosyayı 256x256, metadata'sız JPEG'e çevirir; resim değilse 422."""
    if len(raw) > MAX_BYTES:
        raise validation_failed(FIELD, TOO_LARGE)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(raw))
            if image.format not in ACCEPTED_FORMATS:
                raise validation_failed(FIELD, NOT_AN_IMAGE)
            if image.width * image.height > MAX_PIXELS:
                raise validation_failed(FIELD, "The image has too many pixels.")
            image.load()
            image = ImageOps.exif_transpose(image)
    except ApiError:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise validation_failed(FIELD, NOT_AN_IMAGE) from exc

    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        image = background
    else:
        image = image.convert("RGB")
    image = ImageOps.fit(image, (SIZE, SIZE), Image.Resampling.LANCZOS, centering=(0.5, 0.5))

    out = io.BytesIO()
    # exif/icc verilmediği için çıktıda metadata yoktur.
    image.save(out, "JPEG", quality=JPEG_QUALITY, optimize=True)
    return out.getvalue()


def save(db: Session, user: User, raw: bytes) -> User:
    """Fotoğrafı yükler veya değiştirir. Eski usul photo_url silinir: fotoğraf sonradan
    kaldırılırsa eski adres geri gelmesin."""
    data = normalize(raw)
    digest = hashlib.sha256(data).hexdigest()
    now = clock.now()
    if user.photo is None:
        user.photo = UserPhoto(
            user_id=user.id, data=data, content_type=CONTENT_TYPE, sha256=digest, updated_at=now
        )
    else:
        user.photo.data = data
        user.photo.content_type = CONTENT_TYPE
        user.photo.sha256 = digest
        user.photo.updated_at = now
    user.photo_url = None
    db.commit()
    db.refresh(user)
    return user


def remove(db: Session, user: User) -> None:
    """Yüklenmiş fotoğrafı ve eski usul adresi siler (photoUrl null olur). Idempotent."""
    user.photo = None
    user.photo_url = None
    db.commit()


def public_photo(db: Session, user_id) -> UserPhoto:
    """GET /users/{id}/photo. Profil görünürlüğüyle aynı: silinmiş hesap 404 (askıya alınmış
    ve banlı hesapların profili de açık kalır)."""
    user = users.get_by_id(db, user_id)
    if user is None or user.is_deleted or user.photo is None:
        raise ApiError(404, "NOT_FOUND", "Not found", "This user has no profile photo.")
    return user.photo
