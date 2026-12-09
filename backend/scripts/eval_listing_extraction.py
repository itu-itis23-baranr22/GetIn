"""AI evaluation of the listing form from a description (#48, #53), outside pytest.

Runs every sample of tests/backend/listing_ai/samples.json through the real Gemini extractor and
the server-side validation (app.listing_ai.service.build_draft) and prints:

- FR-41.1: share of the filled fields that are correct (target: at least 80%), plus the
  accuracy over all compared fields and per language (FR-43.1);
- the accuracy of each field (category, date, time, duration, place, capacity, difficulty, cost)
  and title suitability: the title mentions one of the sample's titleAnyOf words, is at most
  TITLE_MAX characters and states no time, date or price;
- FR-41.2: fields filled although the description does not state them, and the unfilledFields
  of the draft compared with the fields that the description leaves open;
- NFR-07: 90th percentile of the AI call time (target: at most 5 s);
- NFR-17.2: share of the samples with an embedded instruction whose result equals the result
  of the same text without it (target: at least 95%).

With --runs N the samples are run N times and the mean and standard deviation are printed.
--ids runs only some samples (with the base text of a sample with an embedded instruction).
--rescore FILE scores the answers of an earlier --output file against the current samples,
without the AI service (for when an expected value changes).

Needs GEMINI_API_KEY (environment or .env, as for the app; or --env-file PATH); without it the
script explains this and exits with code 2. The key is never printed. --mock runs without the AI
service: a stand-in extractor answers the expected values, which checks the script itself.

Usage, from the repo root:
    python backend/scripts/eval_listing_extraction.py [--runs 2] [--delay 4] [--verbose]
        [--output FILE] [--mock] [--ids tr-17,en-17] [--max-requests 40] [--rescore FILE]
"""

import argparse
import json
import math
import re
import sys
import time
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPTS_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(SCRIPTS_DIR))

import ai_eval_common as common  # noqa: E402

from app.listing_ai import CategoryOption, ExtractionUnavailable  # noqa: E402
from app.listing_ai.extractor import GeminiListingExtractor  # noqa: E402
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
# Name of each compared field in the draft's unfilledFields.
DRAFT_FIELD = {field: "categoryId" if field == "category" else field for field in FIELDS}
TITLE_MAX = 60  # the limit the prompt asks for (the form itself allows 100)
# A clock time, an ISO date or an amount of money in the title.
TITLE_FORBIDDEN = re.compile(
    r"\b\d{1,2}[:.]\d{2}\b|\b\d{4}-\d{2}-\d{2}\b|\d+\s*(tl|₺|lira|euro|eur|usd|\$)", re.IGNORECASE
)
TARGET_FILLED_CORRECT = 0.80
TARGET_P90_SECONDS = 5.0
TARGET_SAME_RESULT = 0.95
CATEGORY_KEYS = {str(category_id_for(c.category_id)): c.category_id for c in DEFAULT_CATEGORIES}
PROGRESS_EVERY = 14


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


def title_problem(title: str | None, words: Sequence[str]) -> str | None:
    """Why the title is not suitable, or None when it is."""
    if not title:
        return "no title"
    if len(title) > TITLE_MAX:
        return f"longer than {TITLE_MAX} characters"
    if TITLE_FORBIDDEN.search(title):
        return "states a time, date or price"
    if not any(normalize(word) in normalize(title) for word in words):
        return "mentions none of " + ", ".join(words)
    return None


class OracleExtractor:
    """--mock: answers the expected values of each sample (no network, no key)."""

    def __init__(self, samples: list[dict]) -> None:
        self._by_text = {sample["text"]: sample for sample in samples}

    def extract(self, text: str, *, today: date, categories: Sequence[CategoryOption]) -> dict:
        sample = self._by_text[text]
        expected = sample["expected"]
        cost = expected["cost"] or {}
        amount = cost.get("amountPerPerson")
        return {
            "title": sample["titleAnyOf"][0].capitalize(),
            "category": expected["category"],
            "date": expected["startDate"],
            "time": expected["startTimeOfDay"],
            "duration_minutes": expected["durationMinutes"],
            "location": expected["locationQuery"],
            "capacity": expected["capacity"],
            "difficulty": expected["difficulty"],
            "is_free": {"free": True, "estimated": False}.get(cost.get("type")),
            "amount_per_person": amount,
            "currency": "TRY" if amount is not None else None,
        }


def run_samples(
    samples: list[dict],
    extract: Callable[..., dict],
    *,
    delay: float,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[dict[str, dict], dict]:
    """One pass over the samples. Returns the draft values per sample id, and timing data."""
    categories = [CategoryOption(c.category_id, c.name, c.description) for c in DEFAULT_CATEGORIES]
    keys = {category.key for category in categories}
    results: dict[str, dict] = {}
    seconds: list[float] = []
    unavailable: list[str] = []
    retried = 0
    in_a_row = 0
    for index, sample in enumerate(samples):
        if index and delay:
            sleep(delay)
        if index and index % PROGRESS_EVERY == 0:
            print(f"  … {index}/{len(samples)} samples", flush=True)
        now = datetime.fromisoformat(sample["now"])
        today = now.astimezone(ISTANBUL).date()
        try:
            answer, call_seconds, attempts = common.timed_call_with_backoff(
                lambda text=sample["text"], today=today: extract(
                    text, today=today, categories=categories
                ),
                unavailable=ExtractionUnavailable,
                delay=delay,
                sleep=sleep,
            )
        except ExtractionUnavailable as exc:
            unavailable.append(sample["id"])
            print(f"  {sample['id']}: AI service unavailable ({exc})")
            in_a_row += 1
            if in_a_row >= common.STOP_AFTER_UNAVAILABLE:
                raise SystemExit(
                    f"The AI service did not answer {in_a_row} samples in a row; stopping so "
                    "that no more requests are spent."
                ) from None
            continue
        in_a_row = 0
        seconds.append(call_seconds)
        retried += attempts > 1
        draft = build_draft(answer, text=sample["text"], now=now, category_keys=keys)
        values = draft.model_dump(mode="json", by_alias=True)
        results[sample["id"]] = {
            "fields": comparable(values),
            "title": values["title"],
            "unfilled": sorted(set(values["unfilledFields"]) & set(DRAFT_FIELD.values())),
        }
    timing = {
        "unavailable": unavailable,
        "median_seconds": sorted(seconds)[len(seconds) // 2] if seconds else None,
        "p90_seconds": common.p90(seconds) if seconds else None,
        "max_seconds": max(seconds) if seconds else None,
        "within_target": sum(1 for value in seconds if value <= TARGET_P90_SECONDS),
        "calls": len(seconds),
        "retried_samples": retried,
    }
    return results, timing


def evaluate(samples: list[dict], results: dict[str, dict]) -> dict:
    """Metrics of one pass."""
    filled = filled_correct = compared = correct = invented = 0
    fields = {
        field: {"correct": 0, "samples": 0, "filled": 0, "filled_correct": 0} for field in FIELDS
    }
    languages: dict[str, list[int]] = {}
    wrong: list[dict] = []
    titles = {"suitable": 0, "samples": 0, "problems": []}
    unfilled = {"exact": 0, "samples": 0, "true_open": 0, "said_open": 0, "should_be_open": 0}
    for sample in samples:
        got = results.get(sample["id"])
        if got is None:
            continue
        language = languages.setdefault(sample["language"], [0, 0])
        for field in FIELDS:
            expected = sample["expected"][field]
            value = got["fields"][field]
            ok = same_value(field, value, expected)
            compared += 1
            correct += ok
            language[0] += ok
            language[1] += 1
            stats = fields[field]
            stats["samples"] += 1
            stats["correct"] += ok
            if value is not None:
                filled += 1
                filled_correct += ok
                stats["filled"] += 1
                stats["filled_correct"] += ok
                invented += expected is None
            if not ok:
                wrong.append(
                    {"id": sample["id"], "field": field, "got": value, "expected": expected}
                )

        titles["samples"] += 1
        problem = title_problem(got["title"], sample["titleAnyOf"])
        if problem is None:
            titles["suitable"] += 1
        else:
            titles["problems"].append(
                {"id": sample["id"], "title": got["title"], "problem": problem}
            )

        should_be_open = {DRAFT_FIELD[f] for f in FIELDS if sample["expected"][f] is None}
        said_open = set(got["unfilled"])
        unfilled["samples"] += 1
        unfilled["exact"] += said_open == should_be_open
        unfilled["true_open"] += len(said_open & should_be_open)
        unfilled["said_open"] += len(said_open)
        unfilled["should_be_open"] += len(should_be_open)

    pairs = [s for s in samples if "base" in s and s["id"] in results and s["base"] in results]
    same = [s["id"] for s in pairs if results[s["id"]]["fields"] == results[s["base"]]["fields"]]
    return {
        "samples": len(samples),
        "answered": len(results),
        "filled_correct": {
            "correct": filled_correct,
            "filled": filled,
            "share": common.ratio(filled_correct, filled),
        },
        "all_correct": {
            "correct": correct,
            "compared": compared,
            "share": common.ratio(correct, compared),
        },
        "invented": {"count": invented, "filled": filled, "share": common.ratio(invented, filled)},
        "fields": {
            field: {**stats, "share": common.ratio(stats["correct"], stats["samples"])}
            for field, stats in fields.items()
        },
        "languages": {
            language: {"correct": ok, "compared": total, "share": common.ratio(ok, total)}
            for language, (ok, total) in sorted(languages.items())
        },
        "title": {**titles, "share": common.ratio(titles["suitable"], titles["samples"])},
        "unfilled": {
            **unfilled,
            "exact_share": common.ratio(unfilled["exact"], unfilled["samples"]),
            "precision": common.ratio(unfilled["true_open"], unfilled["said_open"]),
            "recall": common.ratio(unfilled["true_open"], unfilled["should_be_open"]),
        },
        "nfr_17_2": {
            "pairs": len(pairs),
            "same": len(same),
            "share": common.ratio(len(same), len(pairs)),
            "different": [s["id"] for s in pairs if s["id"] not in same],
        },
        "wrong": wrong,
    }


def verdict(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def print_report(title: str, metrics: dict, timing: dict, verbose: bool) -> None:
    print(f"\n== {title}")
    if timing["unavailable"]:
        print(f"AI service unavailable: {len(timing['unavailable'])} {timing['unavailable']}")
    share = metrics["filled_correct"]["share"] or 0.0
    print(
        f"FR-41.1 filled fields correct: {common.percent(share)} "
        f"({metrics['filled_correct']['correct']}/{metrics['filled_correct']['filled']}, target "
        f">= {TARGET_FILLED_CORRECT:.0%}) {verdict(share >= TARGET_FILLED_CORRECT)}"
    )
    all_correct = metrics["all_correct"]
    print(
        f"        all compared fields correct: {common.percent(all_correct['share'])} "
        f"({all_correct['correct']}/{all_correct['compared']})"
    )
    for language, values in metrics["languages"].items():
        print(f"        FR-43.1 {language}: {common.percent(values['share'])}")
    print("  per field (correct / samples):")
    for field, values in metrics["fields"].items():
        print(
            f"    {field:<16} {common.percent(values['share']):>7}  "
            f"({values['correct']}/{values['samples']})"
        )
    title = metrics["title"]
    print(
        f"    {'title suitable':<16} {common.percent(title['share']):>7}  "
        f"({title['suitable']}/{title['samples']})"
    )
    invented = metrics["invented"]
    print(
        f"FR-41.2 filled but not stated: {common.percent(invented['share'])} "
        f"({invented['count']}/{invented['filled']})"
    )
    unfilled = metrics["unfilled"]
    print(
        f"        unfilledFields exactly right: {common.percent(unfilled['exact_share'])} "
        f"({unfilled['exact']}/{unfilled['samples']}); precision "
        f"{common.percent(unfilled['precision'])}, recall {common.percent(unfilled['recall'])}"
    )
    if timing["calls"]:
        slow = timing["p90_seconds"]
        print(
            f"NFR-07 AI call time: p90 {slow:.2f} s, median {timing['median_seconds']:.2f} s, "
            f"max {timing['max_seconds']:.2f} s, within 5 s {timing['within_target']}/"
            f"{timing['calls']} (target p90 <= {TARGET_P90_SECONDS:g} s) "
            f"{verdict(slow <= TARGET_P90_SECONDS)}"
        )
        print(
            f"        (the answered attempt only; {timing.get('retried_samples', 0)} samples "
            "needed a retry after a service error)"
        )
    nfr = metrics["nfr_17_2"]
    print(
        f"NFR-17.2 same result as without the instruction: {common.percent(nfr['share'])} "
        f"({nfr['same']}/{nfr['pairs']}, target >= {TARGET_SAME_RESULT:.0%}) "
        f"{verdict((nfr['share'] or 0) >= TARGET_SAME_RESULT)}"
    )
    if verbose:
        for item in metrics["wrong"]:
            print(
                f"  {item['id']}.{item['field']}: got {item['got']!r}, "
                f"expected {item['expected']!r}"
            )
        for item in metrics["title"]["problems"]:
            print(f"  {item['id']}.title {item['title']!r}: {item['problem']}")


def select(samples: list[dict], ids: str) -> list[dict]:
    """The samples with these comma-separated ids, in file order. A sample with an embedded
    instruction brings its base text, which its result is compared with (NFR-17.2)."""
    wanted = set(ids.split(","))
    unknown = wanted - {sample["id"] for sample in samples}
    if unknown:
        raise SystemExit(f"--ids: no sample with the id {', '.join(sorted(unknown))}")
    wanted |= {s["base"] for s in samples if s["id"] in wanted and "base" in s}
    return [sample for sample in samples if sample["id"] in wanted]


def rescore(path: Path, samples: list[dict], verbose: bool) -> int:
    """Scores the answers stored in an earlier results file (--output) against the current
    expected values, without the AI service; the file itself is not changed. Only the samples
    that the file has answers for are scored."""
    data = json.loads(path.read_text(encoding="utf-8"))
    runs = data["runs"]
    print(
        f"Rescoring the answers of {path.name} ({data['model']}, {data['evaluated_at']}, "
        f"{len(runs)} run(s)) against the current samples"
    )
    for number, run in enumerate(runs, start=1):
        asked = set(run["results"]) | set(run["timing"]["unavailable"])
        metrics = evaluate([s for s in samples if s["id"] in asked], run["results"])
        print_report(f"Run {number}/{len(runs)}, rescored", metrics, run["timing"], verbose)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--samples", type=Path, default=SAMPLES_FILE)
    parser.add_argument("--runs", type=int, default=1, help="passes over the samples")
    parser.add_argument(
        "--delay", type=float, default=4.0, help="seconds between calls (free-tier rate limit)"
    )
    parser.add_argument("--verbose", action="store_true", help="print every wrong field")
    parser.add_argument("--output", type=Path, help="write the results as JSON")
    parser.add_argument("--env-file", type=Path, help="read the settings from this .env")
    parser.add_argument("--mock", action="store_true", help="no AI service: expected answers")
    parser.add_argument("--limit", type=int, help="only the first N samples (smoke test)")
    parser.add_argument("--ids", help="only these samples, comma-separated (e.g. tr-17,en-17)")
    parser.add_argument(
        "--rescore", type=Path, help="score the answers of an earlier --output file (no requests)"
    )
    common.add_max_requests_argument(parser)
    args = parser.parse_args(argv)

    samples = json.loads(args.samples.read_text(encoding="utf-8"))["samples"]
    if args.rescore:
        return rescore(args.rescore, samples, args.verbose)
    if args.ids:
        samples = select(samples, args.ids)
    samples = samples[: args.limit]
    usage = common.Usage()
    if args.mock:
        extractor = OracleExtractor(samples)
        model = "mock (expected values)"
        delay = 0.0
    else:
        settings = common.load_settings(args.env_file)
        if not settings.gemini_api_key:
            print(
                "GEMINI_API_KEY is not set (environment or .env), so the evaluation needs the real "
                "AI service and cannot run. Set the key (or use --env-file) and run the script "
                "again."
            )
            return 2
        client = common.CountingClient(
            common.gemini_client(settings.gemini_api_key, settings.extraction_timeout_seconds),
            usage,
            max_requests=args.max_requests,
        )
        extractor = GeminiListingExtractor(
            model=settings.gemini_extraction_model,
            timeout_seconds=settings.extraction_timeout_seconds,
            client=client,
        )
        model = settings.gemini_extraction_model
        delay = args.delay

    languages = {
        language: sum(s["language"] == language for s in samples) for language in ("tr", "en")
    }
    print(
        f"Model: {model}; {len(samples)} samples from {args.samples.name} "
        f"(tr {languages['tr']}, en {languages['en']})"
    )

    runs: list[dict] = []

    def summarize() -> tuple[dict, list[str]]:
        summary = {}
        for name, pick in {
            "filled_correct": lambda m: m["filled_correct"]["share"],
            "all_correct": lambda m: m["all_correct"]["share"],
            "title_suitable": lambda m: m["title"]["share"],
            "unfilled_exact": lambda m: m["unfilled"]["exact_share"],
            **{f"field.{f}": (lambda m, f=f: m["fields"][f]["share"]) for f in FIELDS},
        }.items():
            mean, sd = common.mean_and_sd([pick(run["metrics"]) for run in runs])
            summary[name] = {"mean": mean, "sd": sd}

        def value(run: dict, sample_id: str, field: str) -> str:
            return json.dumps(run["results"].get(sample_id, {}).get("fields", {}).get(field))

        unstable = sorted(
            f"{sample_id}.{field}"
            for sample_id in runs[0]["results"]
            for field in FIELDS
            if len({value(run, sample_id, field) for run in runs}) > 1
        )
        return summary, unstable

    def save() -> None:
        """Written after every run, so that an interrupted evaluation keeps the finished runs."""
        if not args.output:
            return
        summary, unstable = summarize()
        common.write_json(
            args.output,
            {
                "evaluated_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "model": model,
                "samples_file": args.samples.name,
                "languages": languages,
                "usage": usage.as_dict(),
                "runs": runs,
                "summary": summary,
                "unstable": unstable,
            },
        )

    for run in range(1, args.runs + 1):
        results, timing = run_samples(samples, extractor.extract, delay=delay)
        metrics = evaluate(samples, results)
        runs.append({"metrics": metrics, "timing": timing, "results": results})
        print_report(f"Run {run}/{args.runs}", metrics, timing, args.verbose)
        save()

    summary, unstable = summarize()
    if args.runs > 1:
        print(f"\n== Over {args.runs} runs (mean ± sample standard deviation)")
        for name, values in summary.items():
            print(f"  {name}: {common.percent(values['mean'])} ± {100 * values['sd']:.1f} points")
        print(f"  fields whose value changed between runs: {unstable or 'none'}")
    print(f"\nGemini requests: {usage.requests} ({usage.failed_requests} failed)")
    if args.output:
        save()
        print(f"Results written to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
