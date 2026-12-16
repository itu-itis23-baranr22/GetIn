"""Şemaların ortak parçaları: camelCase alan adları, +03:00 ile serileştirilen zamanlar ve
metinlerde NUL karakteri yasağı."""

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    PlainSerializer,
    ValidatorFunctionWrapHandler,
    field_validator,
)
from pydantic.alias_generators import to_camel

# İstanbul'da yaz saati uygulaması yok: sabit UTC+3 (Requirements Spec, NFR notları).
ISTANBUL = timezone(timedelta(hours=3))

NUL_MESSAGE = "Text must not contain NUL characters."


def _to_istanbul(value: datetime) -> str:
    return value.astimezone(ISTANBUL).isoformat()


# Yanıtlarda her zaman +03:00; girişte her offset kabul edilir (API sözleşmesi).
IstanbulDateTime = Annotated[datetime, PlainSerializer(_to_istanbul, return_type=str)]


def contains_nul(value: object) -> bool:
    """Metinde ya da liste, demet, küme veya sözlükteki (anahtarlar dahil) bir metinde NUL
    karakteri var mı. Modellerin içine bakılmaz: her CamelModel kendi alanlarını denetler."""
    if isinstance(value, str):
        return "\x00" in value
    if isinstance(value, dict):
        return any(contains_nul(key) or contains_nul(item) for key, item in value.items())
    if isinstance(value, list | tuple | set | frozenset):
        return any(contains_nul(item) for item in value)
    return False


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    @field_validator("*", mode="wrap")
    @classmethod
    def _reject_nul(cls, value: Any, handler: ValidatorFunctionWrapHandler) -> Any:
        """PostgreSQL metinlerde NUL (U+0000) saklayamaz ve psycopg böyle bir değeri reddeder;
        doğrulamadan geçen NUL'lu metin 500 veriyordu (#88). Artık 422 döner ve hata alanın
        adını taşır, iç içe modellerde tam yoluyla (`location.address`).

        Gelen metin alanın kendi kurallarından önce denetlenir: e-posta, URL, seçim ya da UUID
        alanına gelen NUL'lu metin de aynı hatayı alır (bu denetim olmasa URL'deki NUL %00
        olarak kaydedilirdi). Liste ve sözlüklerdeki metinler doğrulanmış değerde denetlenir.
        Yanıt modelleri de CamelModel'dir: NUL'lu metinle kurulamazlar.
        """
        if isinstance(value, str) and "\x00" in value:
            raise ValueError(NUL_MESSAGE)
        result = handler(value)
        if contains_nul(result):
            raise ValueError(NUL_MESSAGE)
        return result
