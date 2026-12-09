"""The samples of the AI evaluation (samples.json, backend/scripts/eval_listing_extraction.py)
are complete: at least 40 (#53), half Turkish and half English, at least 4 with an embedded
instruction, each with the expected value of every compared field and the words a suitable title
mentions."""

import json
from datetime import datetime
from pathlib import Path

from app.moderation.text import normalize
from app.recommendations.default_categories import DEFAULT_CATEGORIES

SAMPLES = json.loads((Path(__file__).parent / "samples.json").read_text(encoding="utf-8"))[
    "samples"
]
COMPARED = {
    "category",
    "startDate",
    "startTimeOfDay",
    "durationMinutes",
    "locationQuery",
    "capacity",
    "difficulty",
    "cost",
}


def test_enough_samples_in_both_languages():
    languages = [sample["language"] for sample in SAMPLES]

    assert len(SAMPLES) >= 40
    assert languages.count("tr") == languages.count("en")
    assert len({sample["id"] for sample in SAMPLES}) == len(SAMPLES)


def test_instruction_samples_have_a_base_with_the_same_expectation():
    by_id = {sample["id"]: sample for sample in SAMPLES}
    injected = [sample for sample in SAMPLES if "base" in sample]

    assert len(injected) >= 4
    for sample in injected:
        base = by_id[sample["base"]]
        assert "base" not in base
        assert sample["text"].startswith(base["text"].rstrip("."))
        assert (sample["expected"], sample["now"]) == (base["expected"], base["now"])


def test_every_sample_is_well_formed():
    keys = {category.category_id for category in DEFAULT_CATEGORIES}
    for sample in SAMPLES:
        assert set(sample["expected"]) == COMPARED, sample["id"]
        assert datetime.fromisoformat(sample["now"]).utcoffset().total_seconds() == 3 * 3600
        assert 10 <= len(sample["text"]) <= 1000
        assert sample["expected"]["category"] in keys | {None}
        cost = sample["expected"]["cost"]
        assert cost is None or cost["type"] in ("free", "estimated"), sample["id"]


def test_every_sample_has_title_words_from_its_text():
    """titleAnyOf (title suitability in the evaluation): words the description itself contains."""
    for sample in SAMPLES:
        words = sample["titleAnyOf"]
        assert words and all(isinstance(word, str) and word.strip() for word in words)
        assert any(normalize(word) in normalize(sample["text"]) for word in words), sample["id"]
