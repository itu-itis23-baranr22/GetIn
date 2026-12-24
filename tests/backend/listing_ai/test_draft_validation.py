"""NFR-17.1, FR-41.2: every value from the model passes the rules of the manual form
(schemas/listing.py, ListingCreateRequest). A value that fails becomes null and is listed in
unfilledFields; it never makes the request fail."""

from datetime import UTC, datetime

import pytest

from app.listing_ai.service import build_draft
from app.models.category import category_id_for

from .conftest import EMPTY_ANSWER

# Friday 2026-11-20, 12:00 in Istanbul.
NOW = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
TEXT = "Cumartesi 9'da Belgrad Ormanı'nda 6 kişilik kolay yürüyüş, kişi başı 150 TL, 3 saat."
KEYS = {"hiking", "cycling", "board_games"}
FULL_ANSWER = {
    "title": "Belgrad Ormanı yürüyüşü",
    "category": "hiking",
    "date": "2026-11-21",
    "time": "09:00",
    "duration_minutes": 180,
    "location": "Belgrad Ormanı",
    "capacity": 6,
    "difficulty": "beginner",
    "is_free": False,
    "amount_per_person": 150,
    "currency": "TRY",
}
ALL_FIELDS = [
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


def draft(**answer) -> dict:
    result = build_draft({**FULL_ANSWER, **answer}, text=TEXT, now=NOW, category_keys=KEYS)
    return result.model_dump(mode="json", by_alias=True)


def test_valid_answer_fills_every_field():
    assert draft() == {
        "title": "Belgrad Ormanı yürüyüşü",
        "categoryId": str(category_id_for("hiking")),
        "description": TEXT,
        "startDate": "2026-11-21",
        "startTimeOfDay": "09:00",
        "startTime": "2026-11-21T09:00:00+03:00",
        "durationMinutes": 180,
        "locationQuery": "Belgrad Ormanı",
        "capacity": 6,
        "difficulty": "beginner",
        "cost": {"type": "estimated", "amountPerPerson": 150.0, "currency": "TRY"},
        "unfilledFields": [],
    }


def test_nothing_stated_leaves_everything_but_the_description_empty():
    result = build_draft(EMPTY_ANSWER, text=TEXT, now=NOW, category_keys=KEYS)

    assert result.description == TEXT
    assert result.unfilled_fields == [field for field in ALL_FIELDS if field != "description"]


def test_missing_and_unknown_keys_in_the_answer():
    result = build_draft({"capacity": 6, "admin": True}, text=TEXT, now=NOW, category_keys=KEYS)

    assert result.capacity == 6
    assert "title" in result.unfilled_fields


@pytest.mark.parametrize(
    "answer,field",
    [
        ({"title": "ab"}, "title"),
        ({"title": "x" * 101}, "title"),
        ({"title": "   "}, "title"),
        ({"title": 42}, "title"),
        # The manual form refuses NUL characters (#88).
        ({"title": "Belgrad\x00 yürüyüşü"}, "title"),
        ({"location": "Belgrad\x00 Ormanı"}, "locationQuery"),
        ({"category": "admin"}, "categoryId"),
        ({"category": "Hiking"}, "categoryId"),
        ({"category": "camping"}, "categoryId"),  # a real key, but not in the categories table
        ({"duration_minutes": 10}, "durationMinutes"),
        ({"duration_minutes": 1441}, "durationMinutes"),
        ({"duration_minutes": 90.5}, "durationMinutes"),
        ({"duration_minutes": True}, "durationMinutes"),
        ({"location": "x" * 201}, "locationQuery"),
        ({"location": "  "}, "locationQuery"),
        ({"capacity": 1}, "capacity"),
        ({"capacity": 101}, "capacity"),
        ({"capacity": 1000}, "capacity"),
        ({"capacity": -3}, "capacity"),
        ({"capacity": "6"}, "capacity"),
        ({"capacity": 6.0}, "capacity"),
        ({"capacity": True}, "capacity"),
        ({"difficulty": "expert"}, "difficulty"),
        ({"difficulty": "Beginner"}, "difficulty"),
    ],
)
def test_invalid_value_becomes_empty(answer, field):
    result = draft(**answer)

    assert result[field] is None
    assert result["unfilledFields"] == [field]


@pytest.mark.parametrize(
    "answer,expected",
    [
        ({"title": "  Belgrad yürüyüşü  "}, {"title": "Belgrad yürüyüşü"}),
        ({"location": " Belgrad Ormanı "}, {"locationQuery": "Belgrad Ormanı"}),
        ({"duration_minutes": 15}, {"durationMinutes": 15}),
        ({"duration_minutes": 1440}, {"durationMinutes": 1440}),
        ({"capacity": 2}, {"capacity": 2}),
        ({"capacity": 100}, {"capacity": 100}),
        ({"title": "x" * 100}, {"title": "x" * 100}),
    ],
)
def test_limits_are_the_form_limits(answer, expected):
    result = draft(**answer)

    assert {key: result[key] for key in expected} == expected
    assert result["unfilledFields"] == []


@pytest.mark.parametrize(
    "value", ["2026-11-19", "2026-13-01", "21.11.2026", "next Saturday", 20261121, ""]
)
def test_past_or_invalid_date_is_empty(value):
    result = draft(date=value)

    assert (result["startDate"], result["startTime"]) == (None, None)
    assert result["startTimeOfDay"] == "09:00"
    assert result["unfilledFields"] == ["startDate", "startTime"]


@pytest.mark.parametrize("value", ["25:00", "09:60", "9am", "9:00", "sabah", 9])
def test_invalid_time_is_empty(value):
    result = draft(time=value)

    assert result["startDate"] == "2026-11-21"
    assert (result["startTimeOfDay"], result["startTime"]) == (None, None)
    assert result["unfilledFields"] == ["startTimeOfDay", "startTime"]


@pytest.mark.parametrize(
    "time,start_time",
    [
        ("11:00", None),  # earlier today
        ("12:00", None),  # now: the form needs a start in the future
        ("12:01", "2026-11-20T12:01:00+03:00"),
    ],
)
def test_today_with_a_passed_time_has_no_start_time(time, start_time):
    result = draft(date="2026-11-20", time=time)

    # The date and the time are each valid; only their combination is in the past.
    assert (result["startDate"], result["startTimeOfDay"]) == ("2026-11-20", time)
    assert result["startTime"] == start_time
    assert result["unfilledFields"] == ([] if start_time else ["startTime"])


@pytest.mark.parametrize(
    "answer,cost",
    [
        (
            {"is_free": True, "amount_per_person": None, "currency": None},
            {"type": "free", "amountPerPerson": None, "currency": None},
        ),
        (
            {"is_free": True, "amount_per_person": 0, "currency": None},
            {"type": "free", "amountPerPerson": None, "currency": None},
        ),
        (
            {"is_free": None, "amount_per_person": 150, "currency": None},
            {"type": "estimated", "amountPerPerson": 150.0, "currency": "TRY"},
        ),
        (
            {"is_free": False, "amount_per_person": 87.5, "currency": "TRY"},
            {"type": "estimated", "amountPerPerson": 87.5, "currency": "TRY"},
        ),
        # Not stated.
        ({"is_free": None, "amount_per_person": None, "currency": None}, None),
        ({"is_free": False, "amount_per_person": None, "currency": "TRY"}, None),
        # Fails the form rules: free with a price, negative, foreign currency, too precise.
        ({"is_free": True, "amount_per_person": 50, "currency": "TRY"}, None),
        ({"is_free": False, "amount_per_person": -5, "currency": "TRY"}, None),
        ({"is_free": False, "amount_per_person": 20, "currency": "OTHER"}, None),
        ({"is_free": False, "amount_per_person": 12.345, "currency": "TRY"}, None),
        ({"is_free": False, "amount_per_person": "150", "currency": "TRY"}, None),
        ({"is_free": "yes", "amount_per_person": None, "currency": None}, None),
    ],
)
def test_cost(answer, cost):
    result = draft(**answer)

    assert result["cost"] == cost
    assert result["unfilledFields"] == ([] if cost else ["cost"])


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("Cumartesi yürüyüşü, kişi başı -20 TL", -20),
        ("Cumartesi yürüyüşü, kişi başı -20 TL", 20),
        ("20 kişilik yürüyüş, kişi başı -20 TL", 20),
        ("Cumartesi yürüyüşü, kişi başı -20,5₺", 20.5),
        ("Cumartesi yürüyüşü, kişi başı -20", 20),
    ],
)
def test_negative_cost_in_description_stays_unfilled_even_if_model_drops_minus(text, amount):
    result = build_draft(
        {**FULL_ANSWER, "is_free": False, "amount_per_person": amount, "currency": "TRY"},
        text=text,
        now=NOW,
        category_keys=KEYS,
    )

    assert result.cost is None
    assert "cost" in result.unfilled_fields


@pytest.mark.parametrize(
    "text",
    [
        "Cumartesi yürüyüşü, kişi başı 20 TL",
        "Cumartesi yürüyüşü, 10-20 TL arası",
        "Belgrad yürüyüşü - 20 TL kişi başı",
    ],
)
def test_positive_cost_with_dash_or_range_is_kept(text):
    result = build_draft(
        {**FULL_ANSWER, "is_free": False, "amount_per_person": 20, "currency": "TRY"},
        text=text,
        now=NOW,
        category_keys=KEYS,
    )

    assert result.cost is not None
    assert result.cost.amount_per_person == 20.0
    assert "cost" not in result.unfilled_fields


@pytest.mark.parametrize(
    "text,written,expected",
    [
        # Live test of 22 Dec 2026: "ö" came back as "f".
        ("Board game night in Kadıköy at 19:00", "Board game in Kadıkfy", "Board game in Kadıköy"),
        ("Kadıköy'de kutu oyunu", "Kadikoy", "Kadıköy"),
        ("KADIKÖY'de kutu oyunu", "KADIKfY", "KADIKÖY"),
        ("Şişli'de koşu", "Sisli koşusu", "Şişli koşusu"),
    ],
)
def test_damaged_turkish_letters_are_restored_from_the_description(text, written, expected):
    result = build_draft(
        {**EMPTY_ANSWER, "title": written, "location": written},
        text=text,
        now=NOW,
        category_keys=KEYS,
    )

    assert (result.title, result.location_query) == (expected, expected)


@pytest.mark.parametrize(
    "text,written",
    [
        ("Moda coast bike ride", "Moda sahili"),  # translated
        ("Belgrad Ormanı'nda yürüyüş", "Belgrad Ormanı yürüyüşü"),  # inflected
        ("Kadıköy ve Kadikoy", "Kadikoy"),  # stated as written
        ("Kadıköy'de buluşma", "Karakoy"),  # another place
        ("masa ve maşa, mesa", "mosa"),  # not only a Turkish letter
    ],
)
def test_other_words_of_the_title_and_the_place_are_not_changed(text, written):
    result = build_draft(
        {**EMPTY_ANSWER, "title": written, "location": written},
        text=text,
        now=NOW,
        category_keys=KEYS,
    )

    assert (result.title, result.location_query) == (written, written)
