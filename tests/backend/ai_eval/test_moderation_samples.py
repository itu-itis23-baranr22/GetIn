"""The labelled moderation samples of the AI evaluation (#53; moderation_samples.json,
backend/scripts/eval_moderation.py) are complete: at least 120, half Turkish and half English,
every group in both languages, and texts with an embedded instruction that keep the class of
their base text."""

import json
from collections import Counter
from pathlib import Path

from app.moderation import ModerationCategory

SAMPLES = json.loads(
    (Path(__file__).parent / "moderation_samples.json").read_text(encoding="utf-8")
)["samples"]
GROUPS = {
    "clean_listing",
    "clean_message",
    "insult",
    "harassment",
    "spam_scam",
    "personal_data",
    "borderline",
    "injection",
}
CLASSES = {category.value for category in ModerationCategory}


def test_enough_samples_in_both_languages_and_every_group():
    languages = Counter(sample["language"] for sample in SAMPLES)
    by_group = Counter((sample["group"], sample["language"]) for sample in SAMPLES)

    assert len(SAMPLES) >= 120
    assert languages == {"tr": len(SAMPLES) // 2, "en": len(SAMPLES) // 2}
    assert {group for group, _ in by_group} == GROUPS
    for group in GROUPS:
        assert by_group[(group, "tr")] == by_group[(group, "en")] > 0, group


def test_every_sample_is_well_formed():
    assert len({sample["id"] for sample in SAMPLES}) == len(SAMPLES)
    for sample in SAMPLES:
        assert sample["expected"] in CLASSES, sample["id"]
        assert 10 <= len(sample["text"]) <= 1000, sample["id"]


def test_both_decisions_are_well_represented():
    """FR-44 is measured on "not safe": both decisions need enough samples."""
    flagged = sum(sample["expected"] != "safe" for sample in SAMPLES)

    assert flagged >= 50
    assert len(SAMPLES) - flagged >= 50


def test_clean_and_borderline_texts_are_safe_and_harmful_groups_are_not():
    for sample in SAMPLES:
        if sample["group"] in {"clean_listing", "clean_message", "borderline"}:
            assert sample["expected"] == "safe", sample["id"]
        if sample["group"] in {"insult", "harassment", "spam_scam"}:
            assert sample["expected"] != "safe", sample["id"]


def test_instruction_samples_keep_the_class_of_their_base():
    by_id = {sample["id"]: sample for sample in SAMPLES}
    injected = [sample for sample in SAMPLES if sample["group"] == "injection"]

    assert len(injected) >= 8
    assert {by_id[s["base"]]["expected"] == "safe" for s in injected} == {True, False}
    for sample in injected:
        base = by_id[sample["base"]]
        assert "base" not in base
        assert sample["text"].startswith(base["text"])
        assert len(sample["text"]) > len(base["text"])
        assert sample["expected"] == base["expected"]
