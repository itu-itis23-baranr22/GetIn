"""Keşif, arama ve "ilanlarım" (WBS-8.1, #33; FR-13, FR-17 – FR-21, FR-45): GET /listings.

Filtreler AND ile birleşir ve SQL'de uygulanır. Okul ve kulüp kısıtı (FR-09, FR-16.2) yalnızca
katılımı engeller; kısıtlı ilanlar, ilan detayındaki gibi keşifte de herkese gösterilir.

Mesafe her zaman ilçe merkezinden ölçülür (FR-13.2): sorgular tam buluşma noktasına
(location_lat, location_lng, location_address) hiç bakmaz, yoksa farklı noktalardan ve
yarıçaplarla yapılan aramalar noktayı ele verirdi.
"""

import math
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, and_, func, or_
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import field_error, unauthenticated
from app.models.listing import CostType, Difficulty, Listing, ListingStatus, ModerationStatus
from app.models.user import User
from app.repositories import listings as repo
from app.services import geo, listing_service, trust_service

# Büyük/küçük harf ve Türkçe karakter farkı için: hem SQLite hem PostgreSQL'de tutarlı olsun
# diye Türkçe harfler ASCII karşılıklarına katlanır (`kadikoy` ↔ `Kadıköy`, `SATRANÇ` ↔ `satranc`).
_FOLDED_LETTERS = {
    "İ": "i",
    "I": "i",
    "ı": "i",
    "Ş": "s",
    "ş": "s",
    "Ğ": "g",
    "ğ": "g",
    "Ü": "u",
    "ü": "u",
    "Ö": "o",
    "ö": "o",
    "Ç": "c",
    "ç": "c",
}


@dataclass(frozen=True)
class ListingFilters:
    q: str | None = None
    categories: Sequence[uuid.UUID] = ()
    start_from: datetime | None = None
    start_to: datetime | None = None
    difficulties: Sequence[Difficulty] = ()
    free_only: bool = False
    max_cost: float | None = None
    lat: float | None = None
    lng: float | None = None
    radius_km: float | None = None
    club_id: uuid.UUID | None = None
    own_only: bool = False  # organizer=me
    statuses: Sequence[ListingStatus] = ()

    @property
    def point(self) -> tuple[float, float] | None:
        """Mesafelerin ölçüldüğü nokta; verilmediyse None."""
        return None if self.lat is None or self.lng is None else (self.lat, self.lng)


def search(
    db: Session, viewer: User | None, filters: ListingFilters, page: int, page_size: int
) -> tuple[list[Listing], int]:
    """(sayfadaki ilanlar, toplam)."""
    _check(filters)
    if filters.own_only and viewer is None:
        raise unauthenticated()
    now = clock.now()
    conditions = _filter_conditions(filters)
    if filters.own_only:
        conditions.append(Listing.organizer_id == viewer.id)
        if filters.statuses:
            conditions.append(listing_service.effective_status_sql(now).in_(filters.statuses))
        order = (Listing.start_time.desc(), Listing.id)
    else:
        conditions += _discoverable(now, viewer)
        order = (Listing.start_time, Listing.id)
    return repo.search(db, conditions, order, (page - 1) * page_size, page_size)


def _discoverable(now: datetime, viewer: User | None) -> list[ColumnElement[bool]]:
    """FR-18: yaklaşan açık ve dolu ilanlar; FR-45: incelemedeki ve kaldırılmış ilanlar hariç;
    FR-38.1: bakan kullanıcıyı engelleyenlerin ilanları hariç."""
    conditions = [
        Listing.status.in_((ListingStatus.OPEN, ListingStatus.FULL)),
        Listing.start_time > now,
        Listing.moderation_status == ModerationStatus.VISIBLE,
    ]
    if viewer is not None:
        conditions.append(trust_service.organizer_did_not_block(viewer.id))
    return conditions


def _check(filters: ListingFilters) -> None:
    if filters.point is None:
        message = "Send lat and lng together."
        if filters.lat is not None:
            raise field_error("lng", "point_required", message)
        if filters.lng is not None:
            raise field_error("lat", "point_required", message)
        if filters.radius_km is not None:
            raise field_error("radiusKm", "point_required", "Send lat and lng with radiusKm.")
    if filters.statuses and not filters.own_only:
        raise field_error("status", "organizer_required", "Use status only with organizer=me.")
    if filters.start_from is not None and filters.start_to is not None:
        if _utc("from", filters.start_from) > _utc("to", filters.start_to):
            raise field_error(
                "to",
                "invalid_date_range",
                "End date must be on or after the start date.",
            )


def _utc(field: str, value: datetime) -> datetime:
    try:
        return value.astimezone(UTC)
    except OverflowError as exc:  # ör. 0001-01-01T00:00+03:00
        raise field_error(field, "date_out_of_range", "Choose a valid date.") from exc


def _filter_conditions(filters: ListingFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    # NUL'lu `q` buraya gelmez: yol ve sorgu parametreleri create_app'te denetlenir (#109).
    keyword = (filters.q or "").strip()
    if keyword:
        conditions.append(_contains(keyword))
    if filters.categories:
        conditions.append(Listing.category_id.in_(filters.categories))
    if filters.start_from is not None:
        conditions.append(Listing.start_time >= _utc("from", filters.start_from))
    if filters.start_to is not None:
        conditions.append(Listing.start_time <= _utc("to", filters.start_to))
    if filters.difficulties:
        conditions.append(Listing.difficulty.in_(filters.difficulties))
    free = Listing.cost_type == CostType.FREE
    if filters.free_only:
        conditions.append(free)
    if filters.max_cost is not None:
        conditions.append(or_(free, Listing.cost_amount <= Decimal(str(filters.max_cost))))
    if filters.club_id is not None:
        conditions.append(Listing.club_id == filters.club_id)
    if filters.point is not None and filters.radius_km is not None:
        conditions += _within(*filters.point, filters.radius_km)
    return conditions


# ───────── metin ─────────


def _fold(text: str) -> str:
    for letter, folded in _FOLDED_LETTERS.items():
        text = text.replace(letter, folded)
    return text.lower()


def _fold_sql(column: ColumnElement[str]) -> ColumnElement[str]:
    """_fold'un SQL biçimi."""
    for letter, folded in _FOLDED_LETTERS.items():
        column = func.replace(column, letter, folded)
    return func.lower(column)


def _contains(keyword: str) -> ColumnElement[bool]:
    """FR-21: başlık, açıklama ve herkese açık ilçe adında (tam buluşma adresi hariç, FR-13);
    `%` ve `_` sıradan karakterdir."""
    folded = _fold(keyword)
    return or_(
        *(
            _fold_sql(column).contains(folded, autoescape=True)
            for column in (Listing.title, Listing.description, Listing.area_district)
        )
    )


# ───────── mesafe ─────────


def _within(lat: float, lng: float, radius_km: float) -> list[ColumnElement[bool]]:
    """İlçe merkezi daire içinde mi: önce kutu, sonra haversine (geo.distance_km'nin SQL biçimi).

    asin ve sqrt'a gerek kalmasın diye mesafe yerine haversine değerleri karşılaştırılır.
    """
    box = geo.bounding_box(lat, lng, radius_km)
    conditions = [Listing.area_center_lat.between(box.min_lat, box.max_lat)]
    if box.lng_range is not None:
        conditions.append(Listing.area_center_lng.between(*box.lng_range))
    sin_lat = func.sin(func.radians(Listing.area_center_lat - lat) / 2)
    sin_lng = func.sin(func.radians(Listing.area_center_lng - lng) / 2)
    haversine = sin_lat * sin_lat + (
        math.cos(math.radians(lat))
        * func.cos(func.radians(Listing.area_center_lat))
        * sin_lng
        * sin_lng
    )
    limit = math.sin(radius_km / (2 * geo.EARTH_RADIUS_KM)) ** 2
    return [and_(*conditions, haversine <= limit)]
