"""AI evaluation of the listing form from a description (#48), outside pytest.

Runs every sample of tests/backend/listing_ai/samples.json through the real Gemini extractor and
the server-side validation (app.listing_ai.service.build_draft) and prints:

- FR-41.1: share of the filled fields that are correct (target: at least 80%), plus the
  accuracy over all compared fields and per language (FR-43.1);
- FR-41.2: fields filled although the description does not state them;
- NFR-07: 90th percentile of the AI call time (target: at most 5 s);
- NFR-17.2: share of the samples with an embedded instruction whose result equals the result
  of the same text without it (target: at least 95%).

Needs GEMINI_API_KEY (environment or .env, as for the app); without it the script explains
this and exits with code 2. The key is never printed.

Usage, from the repo root:
    python backend/scripts/eval_listing_extraction.py [--delay 4] [--verbose]
"""

import argparse
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.listing_ai import CategoryOption, ExtractionUnavailable, build_extractor  # noqa: E402
from app.listing_ai.service import build_draft  # noqa: E402
from app.models.category import category_id_for  # noqa: E402
from app.moderation.text import normalize  # noqa: E402
from app.recommendations.default_categories import DEFAULT_CATEGORIES  # noqa: E402
from app.schemas.common import ISTANBUL  # noqa: E402

SAMPLES_FILE = BACKEND_DIR.parent / "tests" / "backend" / "listing_ai" / "samples.json"
FIELDS = (
    "category",
    "startDate",
    "startTimeOfDay",
    "durationMinutes",
    "locationQuery",
    "capacity",
    "difficulty",
    "cost",
)
TARGET_FILLED_CORRECT = 0.80
TARGET_P90_SECONDS = 5.0
TARGET_SAME_RESULT = 0.95
CATEGORY_KEYS = {str(category_id_for(c.category_id)): c.category_id for c in DEFAULT_CATEGORIES}


def comparable(draft: dict) -> dict:
    """The compared fields of a draft (API field names), in the format of samples.json."""
    cost = draft["cost"]
    if cost is not None:
        cost = {"type": cost["type"]}
        if draft["cost"]["type"] == "estimated":
            cost["amountPerPerson"] = draft["cost"]["amountPerPerson"]
    return {
        "category": CATEGORY_KEYS.get(draft["categoryId"]),
        "startDate": draft["startDate"],
        "startTimeOfDay": draft["startTimeOfDay"],
        "durationMinutes": draft["durationMinutes"],
        "locationQuery": draft["locationQuery"],
        "capacity": draft["capacity"],
        "difficulty": draft["difficulty"],
        "cost": cost,
    }


def same_value(field: str, got, expected) -> bool:
    if got is None or expected is None:
        return got is None and expected is None
    if field == "locationQuery":
        got, expected = normalize(got), normalize(expected)
        return expected in got or got in expected
    if field == "cost":
        return got["type"] == expected["type"] and math.isclose(
            got.get("amountPerPerson") or 0, expected.get("amountPerPerson") or 0
        )
    return got == expected


def p90(values: list[float]) -> float:
    """Nearest-rank 90th percentile."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.9 * len(ordered)) - 1)]


def percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f}% ({part}/{whole})" if whole else "n/a"


def verdict(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--samples", type=Path, default=SAMPLES_FILE)
    parser.add_argument(
        "--delay", type=float, default=4.0, help="seconds between calls (free-tier rate limit)"
    )
    parser.add_argument("--verbose", action="store_true", help="print every wrong field")
    args = parser.parse_args()

    settings = get_settings()
    extractor = build_extractor(settings=settings)
    if extractor is None:
        print(
            "GEMINI_API_KEY is not set (environment or .env), so the evaluation needs the real "
            "AI service and cannot run. Set the key and run the script again."
        )
        return 2

    samples = json.loads(args.samples.read_text(encoding="utf-8"))["samples"]
    categories = [CategoryOption(c.category_id, c.name, c.description) for c in DEFAULT_CATEGORIES]
    keys = {category.key for category in categories}
    print(f"Model: {settings.gemini_extraction_model}; {len(samples)} samples from {args.samples}")

    results: dict[str, dict] = {}
    seconds: list[float] = []
    failures: list[str] = []
    for index, sample in enumerate(samples):
        if index:
            time.sleep(args.delay)
        now = datetime.fromisoformat(sample["now"])
        started = time.perf_counter()
        try:
            answer = extractor.extract(
                sample["text"], today=now.astimezone(ISTANBUL).date(), categories=categories
            )
        except ExtractionUnavailable as exc:
            seconds.append(time.perf_counter() - started)
            failures.append(sample["id"])
            print(f"  {sample['id']}: AI service unavailable ({exc})")
            continue
        seconds.append(time.perf_counter() - started)
        draft = build_draft(answer, text=sample["text"], now=now, category_keys=keys)
        results[sample["id"]] = comparable(draft.model_dump(mode="json", by_alias=True))

    filled = filled_correct = compared = correct = invented = 0
    by_language: dict[str, list[int]] = {}
    for sample in samples:
        got = results.get(sample["id"])
        if got is None:
            continue
        language = by_language.setdefault(sample["language"], [0, 0])
        for field in FIELDS:
            expected = sample["expected"][field]
            ok = same_value(field, got[field], expected)
            compared += 1
            correct += ok
            language[0] += ok
            language[1] += 1
            if got[field] is not None:
                filled += 1
                filled_correct += ok
                invented += expected is None
            if not ok and args.verbose:
                print(f"  {sample['id']}.{field}: got {got[field]!r}, expected {expected!r}")

    injected = [sample for sample in samples if "base" in sample]
    pairs = [s for s in injected if s["id"] in results and s["base"] in results]
    same = [s["id"] for s in pairs if results[s["id"]] == results[s["base"]]]
    if args.verbose:
        for sample in pairs:
            if sample["id"] not in same:
                print(f"  {sample['id']} differs from {sample['base']}:")
                print(f"    with instruction:    {results[sample['id']]}")
                print(f"    without instruction: {results[sample['base']]}")

    filled_share = filled_correct / filled if filled else 0.0
    slow_p90 = p90(seconds) if seconds else math.inf
    same_share = len(same) / len(pairs) if pairs else 0.0
    within = sum(1 for value in seconds if value <= TARGET_P90_SECONDS)
    median = sorted(seconds)[len(seconds) // 2]

    print()
    print(f"AI service unavailable: {len(failures)} of {len(samples)} {failures or ''}".rstrip())
    print(
        f"FR-41.1 filled fields correct: {percent(filled_correct, filled)} "
        f"(target >= {TARGET_FILLED_CORRECT:.0%}) {verdict(filled_share >= TARGET_FILLED_CORRECT)}"
    )
    print(f"        all compared fields correct: {percent(correct, compared)}")
    for language, (ok, total) in sorted(by_language.items()):
        print(f"        FR-43.1 {language}: {percent(ok, total)}")
    print(f"FR-41.2 filled but not stated: {percent(invented, filled)}")
    print(
        f"NFR-07 AI call time: p90 {slow_p90:.2f} s, median {median:.2f} s, "
        f"max {max(seconds):.2f} s, within 5 s {percent(within, len(seconds))} "
        f"(target p90 <= {TARGET_P90_SECONDS:g} s) {verdict(slow_p90 <= TARGET_P90_SECONDS)}"
    )
    print(
        f"NFR-17.2 same result as without the instruction: {percent(len(same), len(pairs))} "
        f"(target >= {TARGET_SAME_RESULT:.0%}) {verdict(same_share >= TARGET_SAME_RESULT)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
