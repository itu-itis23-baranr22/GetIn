"""Hesap silme (US-06; FR-06, NFR-09.2).

Kullanıcı satırı silinmez, "silinmiş kullanıcı"ya dönüştürülür: kişisel veriler (ad, e-posta,
şifre, giriş denemeleri) silinir ve `deleted_at` dolar. Satır kalır ki ilanlar, pano mesajları
ve verdiği puanlar yabancı anahtarlarını kaybetmeden "deleted user" adıyla gösterilebilsin
(FR-06.4, FR-06.6). Silinmiş kullanıcının hiçbir token'ı geçerli değildir (bkz. api/deps.py).

Silmede yapılanlar:
- Başlamamış ilanlar `listing_service.cancel_without_check` ile iptal edilir; katılımcı
  bildirimleri (#42) aynı yoldan gider (FR-06.2, US-06-S2).
- Onaylı katılımlar ve bekleyen istekler cezasız geri çekilir, boşalan yer bekleme listesine
  teklif edilir (FR-06.3, US-06-S4). Başlamış etkinliklerdeki onaylı katılım kaydı kalır.
- Okul doğrulama verileri silinir: rozet, okul adresinin hash'i, bekleyen doğrulama istekleri ve
  şifre sıfırlama token'ları (FR-06.1). Hash kalsaydı aynı okul adresi yeni hesapta
  "already used" hatası verirdi.
- Açıklamadan ilan formu doldurma isteklerinin günlük sayımı silinir (#48, FR-06.1).
- Profil verileri silinir: fotoğraf, bio ve ilgi alanları (FR-06.1, US-04); incelemedeki bio'nun
  açık kuyruk kaydı kapanır. Silinmiş hesabın herkese açık profili 404 döner (bkz.
  profile_service.get_public_profile).
- Bildirimler, push tercihleri ve cihaz token'ları silinir (FR-06.1); silinmiş hesabın
  cihazına push gitmez. Başkalarının bildirimlerinde ad saklanmaz (Notification.text);
  orada da "Deleted user" görünür.
- Kulüp üyelikleri ve üyelik istekleri silinir. Son yöneticiyse en eski üye yönetici olur; başka
  üye yoksa kulüp kapanır (FR-15.5, #40). Onay bekleyen kulüp başvuruları reddedilmiş sayılır ve
  moderasyon kuyruğundan çıkar (#51).

- Puanlama (#49): aldığı puanlar silinir, verdiği puanlar isimsiz kalır (FR-06.5, FR-06.6).
  Engellemeleri (iki yönde) silinir; bekleyen no-show itirazları kuyruktan çıkar. Yoklama kaydı
  geçmiş olarak kalır.
- Yasaklı adresler (FR-56.1) ayrı tabloda tutulduğu için silmeden etkilenmez.
"""

import secrets

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import field_error, unauthenticated
from app.core.security import TokenClaims, hash_password, verify_password
from app.models.trust import Rating
from app.models.user import BioStatus, User, UserRole
from app.repositories import auth_records
from app.repositories import listing_parse as listing_parse_repo
from app.repositories import listings as listings_repo
from app.repositories import verification as verification_repo
from app.services import (
    club_service,
    listing_service,
    participation_service,
    profile_service,
    rating_service,
    trust_service,
)
from app.services import notification_service as notices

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

    # Şifre kontrolü sürerken aynı kullanıcının bir PATCH'i commit olmuş olabilir: satır
    # kilitlenip tazelenir, yoksa yüklenenle aynı görünen alanlar (ör. boş fotoğraf) UPDATE'e
    # girmez ve PATCH'in verisi silinmiş satırda kalırdı (FR-06.1). Kilit türü (`key_share`) ve
    # `of`: bkz. profile_service.update_profile.
    db.refresh(user, with_for_update={"of": User, "key_share": True})
    if user.is_deleted:
        raise unauthenticated()

    # Kulüpler ilanlardan önce kilitlenir (club_service ile aynı sıra: kullanıcı, kulüp, ilan).
    club_service.lock_clubs_of(db, user.id)

    now = clock.now()

    # FR-06.2: başlamamış ilanlar iptal edilir (bildirimler cancel_listing ile aynı yoldan).
    for listing in listings_repo.upcoming_for_organizer(db, user.id, now):
        listing_service.cancel_without_check(db, listing, now, ORGANIZER_DELETED_REASON)

    # FR-06.3, US-06-S4: katılımlar cezasız kalkar, yerler bekleme listesine teklif edilir.
    participation_service.withdraw_all_for_user(db, user.id, now)

    # FR-06.1: okul doğrulama verileri.
    user.verified_university_id = None
    user.student_email_hash = None
    user.verified_at = None
    verification_repo.delete_all_for_user(db, user.id)

    # FR-06.1: profil verileri (US-04). İlgi alanı satırları delete-orphan ile silinir; silinen
    # bio için kuyrukta incelenecek bir şey kalmaz.
    user.photo_url = None
    user.photo = None  # yüklenmiş profil fotoğrafı (#167)
    user.bio = None
    user.bio_status = BioStatus.VISIBLE
    user.interests.clear()
    profile_service.close_bio_cases(db, user.id, profile_service.ACCOUNT_DELETED_REASON, now)

    # FR-06.1: kişisel veriler.
    auth_records.delete_login_attempts(db, user.email)
    user.email = _anonymous_email(user)
    user.display_name = DELETED_USER_NAME
    # Hiç kimsenin bilmediği rastgele bir şifre: hesapla giriş yapılamaz.
    user.password_hash = hash_password(secrets.token_urlsafe(32))
    user.role = UserRole.PARTICIPANT
    user.deleted_at = now

    # FR-06.1: açıklamadan form doldurma isteklerinin sayımı (#48).
    listing_parse_repo.delete_for_user(db, user.id)

    # FR-06.1: bildirimler ve cihaz token'ları (#42).
    notices.delete_all_for_user(db, user.id)

    # FR-06.1: kulüp üyelikleri ve bekleyen kulüp başvuruları (#51).
    club_service.remove_user(db, user.id, now)

    # FR-06.5, FR-06.6: aldığı puanlar silinir, verdiği puanlar isimsiz kalır (#49).
    db.execute(delete(Rating).where(Rating.ratee_id == user.id))
    db.execute(update(Rating).where(Rating.rater_id == user.id).values(rater_id=None))
    trust_service.delete_blocks_of(db, user.id)
    rating_service.close_disputes_of(db, user.id, now)

    auth_records.revoke_token(db, claims.jti, claims.user_id, claims.expires_at)
    db.commit()
