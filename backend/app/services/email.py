"""E-posta gönderimi (UT-08, #37).

Kullanım: `sender.send(message)`; uç noktalarda `Depends(get_email_sender)`. `BREVO_API_KEY` varsa
Brevo'nun HTTP API'si kullanılır (Render'ın ücretsiz katmanında SMTP portları kapalı), yoksa
`ConsoleEmailSender`. Gönderim hatası diğer işlemleri durdurmaz (NFR-11): hata loglanır, kullanıcı
yeni link isteyebilir.

Loglara alıcı adresi, link, anahtar ve sağlayıcının serbest biçimli hata metni yazılmaz (NFR-05);
yalnızca HTTP durumu ve Brevo'nun hata kodu yazılır.
"""

import json
import logging
import re
from contextlib import closing
from dataclasses import dataclass, field
from http.client import HTTPException, HTTPSConnection
from typing import Protocol

from app.core.config import get_settings

log = logging.getLogger(__name__)


BREVO_HOST = "api.brevo.com"
BREVO_SEND_PATH = "/v3/smtp/email"
# Hata gövdesi {"code": ..., "message": ...}; `message` alıcı adresini içerebilir, loglanmaz.
_ERROR_CODE = re.compile(r"[A-Za-z_]{1,40}")
_MAX_ERROR_BODY = 4096


@dataclass(frozen=True)
class EmailMessage:
    to: str = field(repr=False)
    subject: str
    text: str = field(repr=False)


class EmailSendError(Exception):
    """E-posta gönderilemedi. Metni loglanabilir: alıcı, link ve anahtar içermez."""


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
            log.warning("no email provider configured; the email was not sent")
        recipient = "<hidden>" if self.production else message.to
        log.info("email to %s: %s\n%s", recipient, message.subject, text)


class BrevoEmailSender:
    """Brevo transactional e-posta API'si (https://developers.brevo.com).

    Yalnızca düz metin gönderilir. `sandbox`: Brevo isteği doğrular ama e-postayı göndermez
    (scripts/send_test_email.py).
    """

    def __init__(
        self,
        api_key: str,
        from_email: str,
        from_name: str,
        *,
        timeout: float = 10.0,
        sandbox: bool = False,
    ) -> None:
        self._api_key = api_key
        self._sender = {"name": from_name, "email": from_email}
        self._timeout = timeout
        self._sandbox = sandbox

    def send(self, message: EmailMessage) -> None:
        payload = {
            "sender": self._sender,
            "to": [{"email": message.to}],
            "subject": message.subject,
            "textContent": message.text,
        }
        if self._sandbox:
            payload["headers"] = {"X-Sib-Sandbox": "drop"}
        headers = {
            "api-key": self._api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        try:
            with closing(HTTPSConnection(BREVO_HOST, timeout=self._timeout)) as connection:
                connection.request(
                    "POST", BREVO_SEND_PATH, body=json.dumps(payload).encode(), headers=headers
                )
                response = connection.getresponse()
                status = response.status
                body = b"" if status in (201, 202) else response.read(_MAX_ERROR_BODY)
        except (OSError, HTTPException, ValueError) as exc:
            # ValueError: anahtarda başlığa yazılamayan karakter; metni anahtarı içerir.
            # `from None`: log.exception zinciri de yazmasın.
            raise EmailSendError(f"Brevo unavailable ({type(exc).__name__})") from None
        if status not in (201, 202):
            raise EmailSendError(f"Brevo refused the email (HTTP {status}, {_error_code(body)})")


def _error_code(body: bytes) -> str:
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return "no code"
    code = data.get("code") if isinstance(data, dict) else None
    if isinstance(code, str) and _ERROR_CODE.fullmatch(code):
        return code
    return "no code"


def build_email_sender() -> EmailSender:
    settings = get_settings()
    if settings.brevo_api_key is not None:
        return BrevoEmailSender(
            settings.brevo_api_key.get_secret_value(),
            settings.email_from,
            settings.email_from_name,
            timeout=settings.email_timeout_seconds,
        )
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
