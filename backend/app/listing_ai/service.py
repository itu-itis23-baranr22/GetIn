"""Listing form from a description: daily limit, AI call and validation (#48, US-27, UC-05).

- NFR-15.2: at most DAILY_PARSE_LIMIT descriptions per user per Istanbul day. Every request
  that reaches the AI service counts, also when it fails (the quota is spent); a refused
  request (429) and a request without an API key do not.
- NFR-11: without an API key, or when the AI service fails, the answer is 503 and the client
  falls back to the manual form; nothing else is affected.
- NFR-17.1, FR-41.2: every value of the model's answer passes the rules of the manual form
  (schemas/listing.py). A value that fails becomes null and is listed in unfilledFields; it
  never fails the request. The description is the organizer's own text. A word of the title or
  the place whose Turkish letters the model damaged ("Kadıkfy") is corrected from it.
- FR-42: nothing is saved or published; the organizer confirms the form with POST /listings.
"""

import math
import re
import unicodedata
from collections.abc import Collection, Mapping
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated, Any

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ApiError, unauthenticated
from app.models.category import Category, category_id_for
from app.models.listing import Difficulty
from app.models.user import User
from app.repositories import listing_parse as repo
from app.schemas.common import ISTANBUL, contains_nul
from app.schemas.listing import (
    CostInput,
    CostOut,
    ListingCreateRequest,
    ListingDraft,
    LocationInput,
)

from .extractor import ListingExtractor
from .models import CategoryOption, ExtractionUnavailable

DAILY_PARSE_LIMIT = 20

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_CLOCK_TIME = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")
_WORD = re.compile(r"[^\W\d_]{4,}")


def parse_description(
    db: Session, user: User, text: str, extractor: ListingExtractor | None
) -> ListingDraft:
    if extractor is None:
        raise _unavailable()
    now = clock.now()
    categories = [
        CategoryOption(category.key, category.name, category.description)
        for category in db.scalars(select(Category).order_by(Category.name))
    ]
    # Commits; the database is not used again while the AI service answers.
    _count_request(db, user, now)
    try:
        answer = extractor.extract(
            text, today=now.astimezone(ISTANBUL).date(), categories=categories
        )
    except ExtractionUnavailable as exc:
        raise _unavailable() from exc
    return build_draft(
        answer, text=text, now=now, category_keys={category.key for category in categories}
    )


def build_draft(
    answer: Mapping[str, Any], *, text: str, now: datetime, category_keys: Collection[str]
) -> ListingDraft:
    """The form from the model's answer; `now` decides which dates are in the past."""
    start_date = _start_date(answer.get("date"), now.astimezone(ISTANBUL).date())
    start_time_of_day = _clock_time(answer.get("time"))
    start_time = None
    if start_date is not None and start_time_of_day is not None:
        start = datetime.combine(start_date, start_time_of_day, tzinfo=ISTANBUL)
        # Same rule as POST /listings: the start must be in the future.
        if start > now:
            start_time = start
    category = answer.get("category")

    values = {
        "title": _text(_restore_letters(answer.get("title"), text), _TITLE),
        "category_id": (
            category_id_for(category)
            if isinstance(category, str) and category in category_keys
            else None
        ),
        "description": text,
        "start_date": start_date,
        "start_time_of_day": start_time_of_day,
        "start_time": start_time,
        "duration_minutes": _form_value(_DURATION, answer.get("duration_minutes")),
        "location_query": _text(_restore_letters(answer.get("location"), text), _ADDRESS),
        "capacity": _form_value(_CAPACITY, answer.get("capacity")),
        "difficulty": _difficulty(answer.get("difficulty")),
        "cost": _cost(answer, text),
    }
    unfilled = [
        ListingDraft.model_fields[name].alias for name, value in values.items() if value is None
    ]
    return ListingDraft(**values, unfilled_fields=unfilled)


# ───────── günlük limit (NFR-15.2) ─────────


def _count_request(db: Session, user: User, now: datetime) -> None:
    """Counts this request or refuses it with 429. Committed before the AI call: a failed call
    still counts, and no transaction stays open while the AI service answers."""
    # Concurrent requests of the same user wait here, so the 21st cannot slip through. The row is
    # read again under the lock: an account deleted after this request signed in is seen here.
    # `key_share` (FOR NO KEY UPDATE on PostgreSQL), the lock of account deletion and profile
    # edits (#83): they wait for each other, but the foreign key checks (FOR KEY SHARE) of
    # transactions that write a notification for this user do not wait. `of`:
    # verified_university is loaded with an outer join, which PostgreSQL cannot lock.
    db.refresh(user, with_for_update={"of": User, "key_share": True})
    # FR-06.1: no count is left for a deleted account.
    if user.is_deleted:
        raise unauthenticated()
    day_start = now.astimezone(ISTANBUL).replace(hour=0, minute=0, second=0, microsecond=0)
    if repo.count_since(db, user.id, day_start) >= DAILY_PARSE_LIMIT:
        next_day = day_start + timedelta(days=1)
        retry_after = max(1, math.ceil((next_day - now).total_seconds()))
        raise ApiError(
            429,
            "DAILY_LIMIT_REACHED",
            "Daily limit reached",
            f"You can use auto-fill at most {DAILY_PARSE_LIMIT} times per day. "
            "Fill in the form manually or try again tomorrow.",
            headers={"Retry-After": str(retry_after)},
        )
    repo.delete_before(db, day_start)
    repo.add(db, user.id, now)
    db.commit()


def _unavailable() -> ApiError:
    """NFR-11, US-27-S4 (API contract: ServiceUnavailable)."""
    return ApiError(
        503,
        "AI_SERVICE_UNAVAILABLE",
        "Auto-fill unavailable",
        "Auto-fill is not available right now. Please fill in the form manually.",
    )


# ───────── değer doğrulama (NFR-17.1) ─────────


def _rule(model: type, field: str) -> TypeAdapter:
    """The type and limits of a field of the manual form, without its alias."""
    info = model.model_fields[field]
    return TypeAdapter(Annotated[info.annotation, *info.metadata])


_TITLE = _rule(ListingCreateRequest, "title")
_DURATION = _rule(ListingCreateRequest, "duration_minutes")
_CAPACITY = _rule(ListingCreateRequest, "capacity")
_ADDRESS = _rule(LocationInput, "address")


def _form_value(rule: TypeAdapter, value: Any) -> Any:
    """`value` if it passes `rule`, else None. Strict: "6", 6.0 and True are not a number."""
    if value is None:
        return None
    try:
        return rule.validate_python(value, strict=True)
    except ValidationError:
        return None


def _text(value: Any, rule: TypeAdapter) -> str | None:
    # The manual form trims the text before checking its length and refuses NUL characters
    # (CamelModel, #88); `rule` has only the length limits.
    if not isinstance(value, str) or contains_nul(value):
        return None
    return _form_value(rule, value.strip())


def _restore_letters(value: Any, text: str) -> Any:
    """`value` with the damaged Turkish letters of its words restored from the description.

    The model sometimes writes a non-ASCII letter wrongly ("Kadıkfy", "Kadikoy" for "Kadıköy").
    A word is changed only when it is not in the description and differs from exactly one word
    of the same length there, only where that word has a non-ASCII letter and `value` an ASCII
    one. Other words (a translated or inflected one) stay as they are."""
    if not isinstance(value, str):
        return value
    source = set(_WORD.findall(unicodedata.normalize("NFC", text)))
    known = {word.casefold() for word in source}

    def restore(match: re.Match[str]) -> str:
        word = match[0]
        if word.casefold() in known:
            return word
        found = {_with_letters_of(word, other) for other in source if len(other) == len(word)}
        found.discard(None)
        return found.pop() if len(found) == 1 else word

    return _WORD.sub(restore, unicodedata.normalize("NFC", value))


def _with_letters_of(word: str, source: str) -> str | None:
    letters = []
    for letter, original in zip(word, source, strict=True):
        if letter.lower() == original.lower():
            letters.append(letter)
        elif letter.isascii() and not original.isascii():
            letters.append(original.upper() if letter.isupper() else original)
        else:
            return None
    return "".join(letters)


def _start_date(value: Any, today: date) -> date | None:
    """YYYY-MM-DD, today or later."""
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed >= today else None


def _clock_time(value: Any) -> time | None:
    """HH:MM on the 24-hour clock."""
    if not isinstance(value, str):
        return None
    match = _CLOCK_TIME.fullmatch(value)
    return time(int(match[1]), int(match[2])) if match else None


def _difficulty(value: Any) -> Difficulty | None:
    try:
        return Difficulty(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _mentions_negative_amount(text: str, amount: Decimal) -> bool:
    """Metinde aynı sayı negatif ücret olarak geçiyorsa (ör. 'kişi başı -20 TL') modelin eksi
    işaretini düşürüp pozitif döndürmesini engeller; '10-20 TL' gibi aralıklara dokunmaz."""
    if amount <= 0:
        return False
    normalized = format(amount.normalize(), "f")
    if "." in normalized:
        whole, frac = normalized.split(".", 1)
        num = rf"{re.escape(whole)}[.,]{re.escape(frac)}0*"
    else:
        num = rf"{re.escape(normalized)}(?:[.,]0+)?"
    currency = r"\s*(?:tl\b|₺|lira\b|try\b)"
    neg = rf"(?<![\w.,])[-−]{num}(?!\d)"
    pos = rf"(?<![\w.,\-−]){num}(?!\d)"
    if re.search(neg + currency, text, re.IGNORECASE):
        return re.search(pos + currency, text, re.IGNORECASE) is None
    return bool(re.search(neg, text)) and re.search(pos, text) is None


def _cost(answer: Mapping[str, Any], text: str = "") -> CostOut | None:
    """Free, or an estimated cost per person in TRY (the only currency of the form)."""
    is_free = answer.get("is_free")
    amount = answer.get("amount_per_person")
    currency = answer.get("currency")
    if is_free not in (True, False, None) or currency not in ("TRY", "OTHER", None):
        return None
    if amount is not None and (isinstance(amount, bool) or not isinstance(amount, int | float)):
        return None
    if is_free is True:
        data = {"type": "free", "amount_per_person": amount}
    elif amount is not None and currency != "OTHER":
        data = {"type": "estimated", "amount_per_person": amount}
    else:
        return None
    try:
        cost = CostInput.model_validate(data)
    except ValidationError:
        return None
    if (
        cost.amount_per_person is not None
        and text
        and _mentions_negative_amount(text, cost.amount_per_person)
    ):
        return None
    return CostOut(
        type=cost.type,
        amount_per_person=(
            float(cost.amount_per_person) if cost.amount_per_person is not None else None
        ),
        currency=cost.currency,
    )
