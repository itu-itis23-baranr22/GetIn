"""Push gönderimi (FR-28). Expo Push Service entegrasyonu Hakan'ın payıdır (WBS-9.2).

`PushSender` arayüzünü uygulayan bir `ExpoPushSender` eklenip `build_push_sender()` onu
dönünce bildirimler telefonlara gider. Şimdilik gönderilecek push'lar loga yazılır.
Gönderim hatasında istisna fırlatılmalıdır; bildirim servisi yeniden dener (US-22-S4).
"""

import logging
from dataclasses import dataclass, field
from typing import Protocol

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class PushMessage:
    tokens: list[str]
    title: str
    body: str
    # İstemcinin bildirime dokununca açacağı yer (listingId, joinRequestId, notificationId).
    data: dict[str, str] = field(default_factory=dict)


class PushSender(Protocol):
    def send(self, message: PushMessage) -> None: ...


class LoggingPushSender:
    """Geliştirme ortamı: push'u göndermez, loga yazar."""

    def send(self, message: PushMessage) -> None:
        log.info("push to %d device(s): %s", len(message.tokens), message.title)


def build_push_sender() -> PushSender:
    return LoggingPushSender()
