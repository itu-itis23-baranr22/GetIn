"""Şemaların ortak parçaları: camelCase alan adları ve +03:00 ile serileştirilen zamanlar."""

from datetime import datetime, timedelta, timezone
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer
from pydantic.alias_generators import to_camel

# İstanbul'da yaz saati uygulaması yok: sabit UTC+3 (Requirements Spec, NFR notları).
ISTANBUL = timezone(timedelta(hours=3))


def _to_istanbul(value: datetime) -> str:
    return value.astimezone(ISTANBUL).isoformat()


# Yanıtlarda her zaman +03:00; girişte her offset kabul edilir (API sözleşmesi).
IstanbulDateTime = Annotated[datetime, PlainSerializer(_to_istanbul, return_type=str)]


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
