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
EXPO_RECEIPT_PATH = "/--/api/v2/push/getReceipts"
EXPO_RECEIPT_BATCH_SIZE = 1000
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


@dataclass(frozen=True)
class PushReceipt:
    accepted: bool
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
            results.extend(self._send_batch(message.tokens[start : start + EXPO_BATCH_SIZE]))
        return results

    def _send_batch(self, tokens: list[str]) -> list[PushTicket]:
        # Expo can display a queued push after the device has switched accounts. Fetch event
        # details from the authenticated notifications screen, never from the push payload.
        payload = [
            {
                "to": token,
                "title": "GetIn",
                "body": "You have a new notification.",
                "data": {"screen": "notifications"},
            }
            for token in tokens
        ]
        status, envelope = self._post(EXPO_SEND_PATH, payload)
        if status is None:
            return [PushTicket(token, error="unavailable", retryable=True) for token in tokens]
        if status != 200:
            retryable = status in (408, 429) or 500 <= status < 600
            return [
                PushTicket(token, error=f"http_{status}", retryable=retryable) for token in tokens
            ]
        tickets = _response_data(envelope)
        if not isinstance(tickets, list) or len(tickets) != len(tokens):
            return [PushTicket(token, error="invalid_response", retryable=True) for token in tokens]
        # Expo, sonuçları istekteki cihazlarla aynı sırada döndürür.
        return [_parse_ticket(token, ticket) for token, ticket in zip(tokens, tickets, strict=True)]

    def get_receipts(self, ticket_ids: list[str]) -> dict[str, PushReceipt]:
        receipts = {}
        for start in range(0, len(ticket_ids), EXPO_RECEIPT_BATCH_SIZE):
            ids = ticket_ids[start : start + EXPO_RECEIPT_BATCH_SIZE]
            _, envelope = self._post(EXPO_RECEIPT_PATH, {"ids": ids})
            data = _response_data(envelope)
            if isinstance(data, dict):
                for ticket_id in ids:
                    receipt = _parse_receipt(data.get(ticket_id))
                    if receipt is not None:
                        receipts[ticket_id] = receipt
        return receipts

    def _post(self, path: str, payload: object) -> tuple[int | None, object]:
        try:
            with closing(HTTPSConnection(EXPO_HOST, timeout=self._timeout)) as connection:
                connection.request(
                    "POST", path, body=json.dumps(payload).encode(), headers=self._headers
                )
                response = connection.getresponse()
                if response.status != 200:
                    return response.status, None
                body = response.read()
        except (OSError, HTTPException):
            return None, None

        try:
            return 200, json.loads(body)
        except (ValueError, RecursionError):
            return 200, None


def _response_data(envelope: object) -> object:
    if isinstance(envelope, dict) and not envelope.get("errors"):
        return envelope.get("data")
    return None


def _error_code(result: dict) -> str:
    details = result.get("details")
    code = details.get("error") if isinstance(details, dict) else None
    # Expo'nun serbest biçimli hata metni cihaz token'ını içerebilir.
    if isinstance(code, str) and code in KNOWN_TICKET_ERRORS:
        return code
    return "ticket_rejected"


def _parse_ticket(token: str, ticket: object) -> PushTicket:
    if isinstance(ticket, dict):
        status = ticket.get("status")
        ticket_id = ticket.get("id")
        if status == "ok" and isinstance(ticket_id, str) and ticket_id.strip():
            return PushTicket(token, ticket_id=ticket_id)
        if status == "error":
            code = _error_code(ticket)
            return PushTicket(token, error=code, retryable=code == RETRYABLE_TICKET_ERROR)
    return PushTicket(token, error="invalid_response", retryable=True)


def _parse_receipt(result: object) -> PushReceipt | None:
    if isinstance(result, dict):
        if result.get("status") == "ok":
            return PushReceipt(accepted=True)
        if result.get("status") == "error":
            code = _error_code(result)
            return PushReceipt(accepted=False, error=code, retryable=code == RETRYABLE_TICKET_ERROR)
    return None


def build_push_sender() -> PushSender:
    settings = get_settings()
    if settings.push_sender == "expo":
        secret = settings.expo_push_access_token
        return ExpoPushSender(
            timeout=settings.expo_push_timeout_seconds,
            access_token=secret.get_secret_value() if secret is not None else None,
        )
    return LoggingPushSender()
