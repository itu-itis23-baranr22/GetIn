"""Push gönderimi (FR-28, WBS-9.2)."""

import json
import logging
from contextlib import closing
from dataclasses import dataclass, field
from http.client import HTTPException, HTTPSConnection
from typing import Protocol

from app.core.config import get_settings

log = logging.getLogger(__name__)

EXPO_HOST = "exp.host"
EXPO_SEND_PATH = "/--/api/v2/push/send"
EXPO_BATCH_SIZE = 100
DEVICE_NOT_REGISTERED = "DeviceNotRegistered"
RETRYABLE_TICKET_ERROR = "MessageRateExceeded"
KNOWN_TICKET_ERRORS = {
    DEVICE_NOT_REGISTERED,
    RETRYABLE_TICKET_ERROR,
    "MessageTooBig",
    "MismatchSenderId",
    "InvalidCredentials",
}


@dataclass(frozen=True)
class PushMessage:
    tokens: list[str] = field(repr=False)
    title: str
    body: str
    # İstemcinin bildirime dokununca açacağı yer (listingId, joinRequestId, notificationId).
    data: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class PushTicket:
    token: str = field(repr=False)
    ticket_id: str | None = None
    error: str | None = None
    retryable: bool = False


class PushSender(Protocol):
    # Log göndericisi ve mevcut test göndericileri cihaz sonucu döndürmez.
    def send(self, message: PushMessage) -> list[PushTicket] | None: ...


class LoggingPushSender:
    """Geliştirme ortamı: cihaz sayısını loga yazar."""

    def send(self, message: PushMessage) -> None:
        log.info("push to %d device(s)", len(message.tokens))


class ExpoPushSender:
    def __init__(self, *, timeout: float = 5.0, access_token: str | None = None) -> None:
        self._timeout = timeout
        self._headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if access_token:
            self._headers["Authorization"] = f"Bearer {access_token}"

    def send(self, message: PushMessage) -> list[PushTicket]:
        results = []
        for start in range(0, len(message.tokens), EXPO_BATCH_SIZE):
            results.extend(
                self._send_batch(message, message.tokens[start : start + EXPO_BATCH_SIZE])
            )
        return results

    def _send_batch(self, message: PushMessage, tokens: list[str]) -> list[PushTicket]:
        payload = [
            {"to": token, "title": message.title, "body": message.body, "data": message.data}
            for token in tokens
        ]
        try:
            with closing(HTTPSConnection(EXPO_HOST, timeout=self._timeout)) as connection:
                connection.request(
                    "POST", EXPO_SEND_PATH, body=json.dumps(payload).encode(), headers=self._headers
                )
                response = connection.getresponse()
                if response.status != 200:
                    retryable = response.status in (408, 429) or 500 <= response.status < 600
                    return [
                        PushTicket(token, error=f"http_{response.status}", retryable=retryable)
                        for token in tokens
                    ]
                body = response.read()
        except (OSError, HTTPException):
            return [PushTicket(token, error="unavailable", retryable=True) for token in tokens]

        try:
            envelope = json.loads(body)
        except (ValueError, RecursionError):
            envelope = None
        if not isinstance(envelope, dict) or envelope.get("errors"):
            return [PushTicket(token, error="invalid_response", retryable=True) for token in tokens]
        tickets = envelope.get("data")
        if not isinstance(tickets, list) or len(tickets) != len(tokens):
            return [PushTicket(token, error="invalid_response", retryable=True) for token in tokens]
        # Expo, sonuçları istekteki cihazlarla aynı sırada döndürür.
        return [_parse_ticket(token, ticket) for token, ticket in zip(tokens, tickets, strict=True)]


def _parse_ticket(token: str, ticket: object) -> PushTicket:
    if isinstance(ticket, dict):
        status = ticket.get("status")
        ticket_id = ticket.get("id")
        if status == "ok" and isinstance(ticket_id, str) and ticket_id.strip():
            return PushTicket(token, ticket_id=ticket_id)
        if status == "error":
            details = ticket.get("details")
            code = details.get("error") if isinstance(details, dict) else None
            # Expo'nun serbest biçimli hata metni cihaz token'ını içerebilir.
            if not isinstance(code, str) or code not in KNOWN_TICKET_ERRORS:
                code = "ticket_rejected"
            return PushTicket(token, error=code, retryable=code == RETRYABLE_TICKET_ERROR)
    return PushTicket(token, error="invalid_response", retryable=True)


def build_push_sender() -> PushSender:
    settings = get_settings()
    if settings.push_sender == "expo":
        secret = settings.expo_push_access_token
        return ExpoPushSender(
            timeout=settings.expo_push_timeout_seconds,
            access_token=secret.get_secret_value() if secret is not None else None,
        )
    return LoggingPushSender()
