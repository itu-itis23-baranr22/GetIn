"""Hesap silme (US-06; FR-06, NFR-09.2).

Kullanıcı satırı silinmez, "silinmiş kullanıcı"ya dönüştürülür: kişisel veriler (ad, e-posta,
şifre, giriş denemeleri) silinir ve `deleted_at` dolar. Satır kalır ki ilanlar, pano mesajları
ve verdiği puanlar yabancı anahtarlarını kaybetmeden "deleted user" adıyla gösterilebilsin
(FR-06.4, FR-06.6). Silinmiş kullanıcının hiçbir token'ı geçerli değildir (bkz. api/deps.py).

Henüz olmayan modüller geldiğinde `delete_account()`'a eklenecek adımlar:
- Profil (#25, US-04): bio, fotoğraf ve ilgi alanları silinir.
- Katılım (#34): onaylı katılımlar ve bekleyen istekler cezasız kaldırılır, yer bekleme
  listesindeki ilk kişiye teklif edilir (FR-06.3, US-06-S4).
- Bildirim (#42): iptal edilen ilanların katılımcılarına bildirim gider (FR-06.2, US-06-S2).
- Puanlama (#49): aldığı puanlar silinir, verdiği puanlar isimsiz kalır (FR-06.5, FR-06.6).
- Yasaklı adresler (FR-56.1) ayrı tabloda tutulduğu için silmeden etkilenmez.
"""

import secrets

from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import field_error
from app.core.security import TokenClaims, hash_password, verify_password
from app.models.listing import ListingStatus
from app.models.user import User, UserRole
from app.repositories import auth_records
from app.repositories import listings as listings_repo

DELETED_USER_NAME = "Deleted user"
ORGANIZER_DELETED_REASON = "The organizer deleted their account."
WRONG_PASSWORD_MESSAGE = "The password is wrong"


def _anonymous_email(user: User) -> str:
    # `users.email` benzersiz ve boş olamaz; adres kişisel veri olduğu için yerine
    # kimseye ait olamayacak bir adres yazılır (.invalid, RFC 2606).
    return f"deleted-{user.id.hex}@deleted.invalid"


def delete_account(db: Session, user: User, password: str, claims: TokenClaims) -> None:
    """Şifreyle onaylanan hesabı siler (FR-06.1). Şifre yanlışsa 422 döner, hiçbir şey değişmez."""
    if not verify_password(password, user.password_hash):
        raise field_error("password", "wrong_password", WRONG_PASSWORD_MESSAGE)

    now = clock.now()

    # FR-06.2: başlamamış ilanlar iptal edilir. Bildirim #42 ile gelecek.
    for listing in listings_repo.upcoming_for_organizer(db, user.id, now):
        listing.status = ListingStatus.CANCELLED
        listing.cancelled_at = now
        listing.cancel_reason = ORGANIZER_DELETED_REASON
        listing.updated_at = now

    # FR-06.1: kişisel veriler.
    auth_records.delete_login_attempts(db, user.email)
    user.email = _anonymous_email(user)
    user.display_name = DELETED_USER_NAME
    # Hiç kimsenin bilmediği rastgele bir şifre: hesapla giriş yapılamaz.
    user.password_hash = hash_password(secrets.token_urlsafe(32))
    user.role = UserRole.PARTICIPANT
    user.deleted_at = now

    auth_records.revoke_token(db, claims.jti, claims.user_id, claims.expires_at)
    db.commit()
