"""İlan istek ve yanıt şemaları (API sözleşmesi: ListingCreateRequest, ListingUpdateRequest,
ListingDetail, ListingPage, CancelListingResponse, ParseDescriptionRequest, ListingDraft;
FR-10 – FR-13, FR-18, FR-41)."""

import uuid
from datetime import date, time
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, PlainSerializer, field_validator, model_validator

from app.models.listing import Audience, CostType, Difficulty, JoinMode, ListingStatus
from app.models.listing import ModerationStatus as ModerationStatusEnum
from app.schemas.common import CamelModel, IstanbulDateTime
from app.schemas.user import Trust, VerifiedStudentBadge

TITLE_MIN, TITLE_MAX = 3, 100
DESCRIPTION_MAX = 2000
REQUIREMENTS_MAX = 500
ADDRESS_MAX = 200
DURATION_MIN, DURATION_MAX = 15, 1440
CAPACITY_MIN, CAPACITY_MAX = 2, 100
REASON_MAX = 300


def _strip(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


# ───────── istekler ─────────


class LocationInput(CamelModel):
    """Haritada seçilen buluşma noktası; ilçe (publicArea) sunucuda bulunur."""

    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    address: str = Field(min_length=1, max_length=ADDRESS_MAX)

    _strip_address = field_validator("address", mode="before")(_strip)


class CostInput(CamelModel):
    type: CostType
    amount_per_person: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    currency: Literal["TRY"] | None = None

    @model_validator(mode="after")
    def check_amount(self) -> Self:
        if self.type is CostType.ESTIMATED:
            if self.amount_per_person is None:
                raise ValueError("Enter the estimated cost per person.")
            self.currency = "TRY"
        else:
            if self.amount_per_person not in (None, Decimal(0)):
                raise ValueError("A free listing cannot have a cost per person.")
            self.amount_per_person = None
            self.currency = None
        return self


class ListingCreateRequest(CamelModel):
    title: str = Field(min_length=TITLE_MIN, max_length=TITLE_MAX)
    category_id: uuid.UUID
    description: str = Field(min_length=1, max_length=DESCRIPTION_MAX)
    start_time: AwareDatetime
    duration_minutes: int = Field(ge=DURATION_MIN, le=DURATION_MAX)
    location: LocationInput
    capacity: int = Field(ge=CAPACITY_MIN, le=CAPACITY_MAX)
    # #171: organizatör dahil en az bu kadar kişi; en fazla kapasite (services/listing_service).
    min_participants: int | None = Field(default=None, ge=CAPACITY_MIN, le=CAPACITY_MAX)
    difficulty: Difficulty
    requirements: str | None = Field(default=None, max_length=REQUIREMENTS_MAX)
    cost: CostInput
    join_mode: JoinMode
    audience: Audience = Audience.EVERYONE
    restricted_university_id: uuid.UUID | None = None
    club_id: uuid.UUID | None = None

    _strip_text = field_validator("title", "description", "requirements", mode="before")(_strip)

    @field_validator("requirements")
    @classmethod
    def empty_requirements_is_none(cls, value: str | None) -> str | None:
        return value or None


# Güncellemede gönderilmemiş alan değişmez; bu alanlar gönderilirse null olamaz.
_NOT_NULLABLE = (
    "title",
    "category_id",
    "description",
    "start_time",
    "duration_minutes",
    "location",
    "capacity",
    "difficulty",
    "cost",
    "join_mode",
    "audience",
)


class ListingUpdateRequest(CamelModel):
    """Yalnızca gönderilen alanlar değişir. `clubId` burada değiştirilemez."""

    title: str | None = Field(default=None, min_length=TITLE_MIN, max_length=TITLE_MAX)
    category_id: uuid.UUID | None = None
    description: str | None = Field(default=None, min_length=1, max_length=DESCRIPTION_MAX)
    start_time: AwareDatetime | None = None
    duration_minutes: int | None = Field(default=None, ge=DURATION_MIN, le=DURATION_MAX)
    location: LocationInput | None = None
    capacity: int | None = Field(default=None, ge=CAPACITY_MIN, le=CAPACITY_MAX)
    # null gönderilirse kural kalkar (#171).
    min_participants: int | None = Field(default=None, ge=CAPACITY_MIN, le=CAPACITY_MAX)
    difficulty: Difficulty | None = None
    requirements: str | None = Field(default=None, max_length=REQUIREMENTS_MAX)
    cost: CostInput | None = None
    join_mode: JoinMode | None = None
    audience: Audience | None = None
    restricted_university_id: uuid.UUID | None = None

    _strip_text = field_validator("title", "description", "requirements", mode="before")(_strip)

    @field_validator(*_NOT_NULLABLE)
    @classmethod
    def not_null(cls, value: object) -> object:
        # Yalnızca açıkça gönderilen değerler doğrulanır; varsayılan None buraya gelmez.
        if value is None:
            raise ValueError("This field cannot be empty.")
        return value

    @field_validator("requirements")
    @classmethod
    def empty_requirements_is_none(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def at_least_one_field(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change.")
        return self


class CancelListingRequest(CamelModel):
    reason: str | None = Field(default=None, max_length=REASON_MAX)

    _strip_reason = field_validator("reason", mode="before")(_strip)


# ───────── yanıtlar ─────────


class GeoPoint(CamelModel):
    lat: float
    lng: float


class PublicAreaOut(CamelModel):
    district: str
    city: str
    center: GeoPoint


class ExactLocationOut(CamelModel):
    lat: float
    lng: float
    address: str


class CostOut(CamelModel):
    type: CostType
    amount_per_person: float | None
    currency: Literal["TRY"] | None


class CategoryRef(CamelModel):
    id: uuid.UUID
    name: str


class UniversityRef(CamelModel):
    id: uuid.UUID
    name: str


class UserSummary(CamelModel):
    """Başka kaynakların içinde kullanıcının herkese açık kısa görünümü."""

    id: uuid.UUID
    display_name: str
    photo_url: str | None = None
    verified_student: VerifiedStudentBadge | None = None
    trust: Trust = Trust()


class UserSummaryPage(CamelModel):
    page: int
    page_size: int
    total_items: int
    items: list[UserSummary]


class ViewerRelation(CamelModel):
    # participant ve applicant katılım akışıyla (#34) gelecek.
    role: Literal["organizer", "participant", "applicant", "none"]
    join_request_id: uuid.UUID | None = None
    join_request_status: str | None = None
    # Yalnızca tekrarlanan işaretli mesajlar nedeniyle otomatik çıkarılmada dolu.
    removal_reason: str | None = None


class ClubBadge(CamelModel):
    """Resmi kulüp etkinliklerinde gösterilir (FR-16)."""

    id: uuid.UUID
    name: str
    logo_url: str | None


class ListingSummary(CamelModel):
    """İlanın keşif, arama, harita ve önerilerdeki görünümü (sözleşme: ListingSummary). Tam
    buluşma noktası yoktur (FR-13)."""

    id: uuid.UUID
    title: str
    category: CategoryRef
    start_time: IstanbulDateTime
    duration_minutes: int
    public_area: PublicAreaOut
    # İlçe merkezine, tam km (FR-13.2); istekte nokta verilmediyse null.
    distance_km: int | None = None
    capacity: int
    places_left: int
    waitlist_only: bool
    # #171: en az katılımcı sayısı (yoksa null) ve şu an sayılan kişi (organizatör + onaylılar).
    min_participants: int | None = None
    participant_count: int
    difficulty: Difficulty
    cost: CostOut
    join_mode: JoinMode
    audience: Audience
    status: ListingStatus
    organizer: UserSummary
    club: ClubBadge | None = None


class ListingPage(CamelModel):
    page: int
    page_size: int
    total_items: int
    items: list[ListingSummary]


class ListingDetail(ListingSummary):
    """Sözleşmede ListingSummary + ayrıntılar (allOf)."""

    description: str
    exact_location: ExactLocationOut | None
    requirements: str | None
    restricted_university: UniversityRef | None
    viewer: ViewerRelation
    moderation_status: ModerationStatusEnum
    created_at: IstanbulDateTime
    updated_at: IstanbulDateTime
    cancelled_at: IstanbulDateTime | None = None
    # #171: yalnızca sistemin iptalinde ("Not enough participants"); organizatörün yazdığı
    # gerekçe gösterilmez.
    cancel_reason: str | None = None


class CancelListingResponse(CamelModel):
    listing: ListingDetail
    late_cancellation: bool
    notified_users: int


class CategoryOut(CamelModel):
    id: uuid.UUID
    name: str
    description: str


class CategoryList(CamelModel):
    items: list[CategoryOut]


# ───────── açıklamadan form doldurma (#48, US-27) ─────────

PARSE_TEXT_MIN, PARSE_TEXT_MAX = 10, 1000


class ParseDescriptionRequest(CamelModel):
    text: str = Field(min_length=PARSE_TEXT_MIN, max_length=PARSE_TEXT_MAX)

    _strip_text = field_validator("text", mode="before")(_strip)


def _clock_time(value: time) -> str:
    return value.strftime("%H:%M")


# Yanıtta "09:00" (saniyesiz).
ClockTime = Annotated[time, PlainSerializer(_clock_time, return_type=str)]

DraftField = Literal[
    "title",
    "categoryId",
    "description",
    "startDate",
    "startTimeOfDay",
    "startTime",
    "durationMinutes",
    "locationQuery",
    "capacity",
    "difficulty",
    "cost",
]


class ListingDraft(CamelModel):
    """Açıklamadan doldurulan form (FR-41). Belirtilmeyen ya da form kurallarından geçmeyen değer
    null'dır ve `unfilledFields`'ta yer alır. Hiçbir şey kaydedilmez (FR-42).

    Sözleşmeye (#62) ek, PO kararı: `startDate` ve `startTimeOfDay` tarihi ve saati ayrı verir.
    İkisi de belli ve başlangıç gelecekteyse `startTime` da dolar; yalnızca biri belliyse
    `startTime` boş kalır (US-27-S6: "Cumartesi sabah" → tarih var, saat yok).
    """

    title: str | None
    category_id: uuid.UUID | None
    # Organizatörün kendi metni (PO kararı): açıklama uydurulmaz.
    description: str | None
    start_date: date | None
    start_time_of_day: ClockTime | None
    start_time: IstanbulDateTime | None
    duration_minutes: int | None
    # Haritada aranacak yer adı; koordinat yok, nokta istemcide seçilir.
    location_query: str | None
    capacity: int | None
    difficulty: Difficulty | None
    cost: CostOut | None
    unfilled_fields: list[DraftField]
