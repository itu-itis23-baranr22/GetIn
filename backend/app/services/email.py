"""E-posta gönderimi (UT-08). Gerçek sağlayıcı deploy aşamasında (#37) seçilecek.

Kullanım: `sender.send(message)`; uç noktalarda `Depends(get_email_sender)`.
Sağlayıcı (ör. Resend, Brevo) `EmailSender` arayüzünü uygulayan bir sınıf olarak eklenir ve
`build_email_sender()` ayarlara göre onu döner. Gönderim hatası diğer işlemleri durdurmaz
(NFR-11): hata loglanır, kullanıcı yeni link isteyebilir.
"""

import logging
import re
from dataclasses import dataclass
from typing import Protocol

from app.core.config import get_settings

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    text: str


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class ConsoleEmailSender:
    """Geliştirme ortamı: e-postayı göndermez, loga yazar (link geliştiriciye görünsün diye).

    Production'da (gerçek sağlayıcı bağlanmadan) linklerdeki token gizlenir: tek kullanımlık
    şifre sıfırlama linkleri loglara düşmesin. O durumda e-postalar gitmez, uyarı loglanır.
    """

    def __init__(self, production: bool = False) -> None:
        self.production = production

    def send(self, message: EmailMessage) -> None:
        text = message.text
        if self.production:
            text = re.sub(r"token=[A-Za-z0-9_-]+", "token=<hidden>", text)
            log.warning("no email provider configured; email to %s was not sent", message.to)
        log.info("email to %s: %s\n%s", message.to, message.subject, text)


def build_email_sender() -> EmailSender:
    settings = get_settings()
    return ConsoleEmailSender(production=settings.environment.strip().lower() == "production")


def send_safely(sender: EmailSender, message: EmailMessage) -> None:
    """NFR-11: e-posta servisi çalışmasa da istek başarılı döner; hata loglanır."""
    try:
        sender.send(message)
    except Exception:
        log.exception("email could not be sent: %s", message.subject)


# ───────── şablonlar ─────────


def _link(path: str, token: str) -> str:
    return f"{get_settings().frontend_url.rstrip('/')}{path}?token={token}"


def student_verification_email(to: str, university: str, token: str) -> EmailMessage:
    link = _link("/verify-student", token)
    return EmailMessage(
        to=to,
        subject="GetIn: okul e-postanı doğrula / verify your university email",
        text=(
            f"{university} öğrencisi olduğunu doğrulamak için bu linki aç (24 saat geçerli):\n"
            f"{link}\n\n"
            f"Open this link to confirm that you are a student of {university} "
            "(valid for 24 hours).\n\n"
            "Bu isteği sen yapmadıysan bu e-postayı yok sayabilirsin. / If you did not "
            "request this, you can ignore this email."
        ),
    )


def password_reset_email(to: str, token: str) -> EmailMessage:
    link = _link("/reset-password", token)
    return EmailMessage(
        to=to,
        subject="GetIn: şifreni sıfırla / reset your password",
        text=(
            f"Yeni şifre belirlemek için bu linki aç (1 saat geçerli, tek kullanımlık):\n{link}\n\n"
            "Open this link to set a new password (valid for 1 hour, single use).\n\n"
            "Bu isteği sen yapmadıysan bu e-postayı yok sayabilirsin; şifren değişmez. / If you "
            "did not request this, ignore this email; your password stays the same."
        ),
    )
