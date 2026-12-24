"""The AI evaluation scripts (#53, backend/scripts/eval_*.py) without the AI service.

--mock replaces the AI service with a stand-in that gives the expected answers, so these tests
check the scripts themselves: they run over the whole sample sets, compute the metrics and write
the results file. No test reaches the network (GEMINI_API_KEY is blank in tests/backend).
"""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "backend" / "scripts"


def load(name: str):
    """A script of backend/scripts as a module (the scripts are not a package)."""
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, SCRIPTS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run_mock(script: str, tmp_path: Path, *extra: str) -> dict:
    output = tmp_path / f"{script}.json"
    assert load(script).main(["--mock", "--runs", "2", "--output", str(output), *extra]) == 0
    return json.loads(output.read_text(encoding="utf-8"))


def test_moderation_mock_scores_the_expected_answers_and_measures_the_keywords(tmp_path, capsys):
    results = run_mock("eval_moderation", tmp_path)

    assert results["model"] == "mock (expected classes)"
    assert results["usage"]["requests"] == 0
    assert len(results["gemini"]["runs"]) == 2
    for run in results["gemini"]["runs"]:
        assert run["samples"] >= 120
        assert (run["precision"], run["recall"], run["f1"]) == (1.0, 1.0, 1.0)
        assert run["confusion"]["fp"] == run["confusion"]["fn"] == 0
        assert run["nfr_17_2"]["share"] == 1.0
    assert results["gemini"]["unstable"] == []
    # The keyword list (FR-46) is measured for real: it misses most harassment and spam.
    keyword = results["keyword"]
    assert 0 < keyword["recall"] < 0.7
    assert keyword["groups"]["clean_listing"]["decision_correct"] == 20
    assert "FR-44 not safe" in capsys.readouterr().out


def test_listing_extraction_mock_scores_every_field_and_the_title(tmp_path):
    results = run_mock("eval_listing_extraction", tmp_path)

    assert results["languages"]["tr"] == results["languages"]["en"] >= 20
    for run in results["runs"]:
        metrics = run["metrics"]
        assert metrics["filled_correct"]["share"] == 1.0
        assert metrics["all_correct"]["share"] == 1.0
        assert {field["share"] for field in metrics["fields"].values()} == {1.0}
        assert metrics["title"]["share"] == 1.0
        assert metrics["unfilled"]["exact_share"] == 1.0
        assert metrics["invented"]["count"] == 0
        assert metrics["nfr_17_2"]["share"] == 1.0
    assert results["unstable"] == []


def test_listing_extraction_ids_runs_those_samples_with_their_base_text(tmp_path):
    results = run_mock("eval_listing_extraction", tmp_path, "--ids", "tr-17,en-01-inj")

    for run in results["runs"]:
        assert set(run["results"]) == {"tr-17", "en-01", "en-01-inj"}
        assert run["metrics"]["nfr_17_2"]["pairs"] == 1
    with pytest.raises(SystemExit, match="no sample with the id xx-99"):
        load("eval_listing_extraction").main(["--mock", "--ids", "tr-17,xx-99"])


def test_listing_extraction_rescore_scores_stored_answers_without_requests(tmp_path, capsys):
    """--rescore: the stored answers against the current expected values (#53: tr-17 and en-17
    after the PO decision of 5 Dec 2026)."""
    results = run_mock("eval_listing_extraction", tmp_path, "--ids", "tr-17,en-17")
    for run in results["runs"]:
        # The answer of the earlier rule, "7 days after the coming Thursday".
        run["results"]["tr-17"]["fields"]["startDate"] = "2026-12-03"
    stored = tmp_path / "stored.json"
    stored.write_text(json.dumps(results), encoding="utf-8")
    capsys.readouterr()

    assert load("eval_listing_extraction").main(["--rescore", str(stored), "--verbose"]) == 0

    out = capsys.readouterr().out
    assert "Run 2/2, rescored" in out
    assert "tr-17.startDate: got '2026-12-03', expected '2026-11-26'" in out
    assert "en-17.startDate" not in out
    assert json.loads(stored.read_text(encoding="utf-8")) == results  # the file is not changed


def test_recommendations_mock_ranks_the_interest_categories_first(tmp_path):
    results = run_mock("eval_recommendations", tmp_path)

    assert results["usage"]["requests"] == 0
    for run in results["runs"]:
        assert run["complete"]
        assert run["seed_summary"]["precision_at_5"] == 1.0
        evaluation = run["evaluation_summary"]
        # One per category with demo listings (the 10 of seed_demo.py).
        assert evaluation["users"] == 10
        assert evaluation["r_precision_at_5"] == evaluation["precision_at_1"] == 1.0
        # One interest with fewer than 5 listings: precision@5 cannot reach 100%.
        assert evaluation["precision_at_5"] < 1.0


@pytest.mark.parametrize(
    "script", ["eval_moderation", "eval_listing_extraction", "eval_recommendations"]
)
def test_without_a_key_the_scripts_explain_and_exit_with_code_2(script, capsys):
    assert load(script).main([]) == 2
    assert "GEMINI_API_KEY is not set" in capsys.readouterr().out


# ───────── ai_eval_common ─────────


class ServiceError(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(f"HTTP {code}")
        self.code = code


class Unavailable(Exception):
    pass


def failing(*codes: int | None):
    """A call that fails with these HTTP statuses (None: a bad answer, not the service) and then
    returns "ok"."""
    remaining = list(codes)

    def call():
        if remaining:
            code = remaining.pop(0)
            if code is None:
                raise Unavailable("bad answer")
            raise Unavailable("service") from ServiceError(code)
        return "ok"

    return call


def test_service_errors_are_retried_with_the_backoff_of_the_background_job():
    common = load("ai_eval_common")
    waits: list[float] = []

    result = common.call_with_backoff(
        failing(503, 500, 429), unavailable=Unavailable, delay=2, sleep=waits.append
    )

    # Backoff skips 1, 2, 4 runs; after a 429 ten times as many (Backoff.failed).
    assert result == "ok"
    assert waits == [2, 4, 80]


def test_a_bad_answer_is_not_retried_and_retries_end():
    common = load("ai_eval_common")
    waits: list[float] = []

    with pytest.raises(Unavailable):
        common.call_with_backoff(
            failing(None), unavailable=Unavailable, delay=2, sleep=waits.append
        )
    with pytest.raises(Unavailable):
        common.call_with_backoff(
            failing(503, 503, 503, 503), unavailable=Unavailable, delay=2, sleep=waits.append
        )
    assert waits == [2, 4, 8]


def test_a_run_stops_when_the_service_does_not_answer_several_samples_in_a_row():
    moderation = load("eval_moderation")
    calls: list[str] = []

    def classify(text):
        calls.append(text)
        raise moderation.ClassifierUnavailable("bad answer")

    samples = [
        {"id": f"s{i}", "text": f"text {i}", "expected": "safe", "group": "x", "language": "en"}
        for i in range(10)
    ]
    with pytest.raises(SystemExit, match="5 samples in a row"):
        moderation.run_gemini(samples, classify, delay=0)
    assert len(calls) == 5


def test_the_counting_client_counts_requests_tokens_and_model_versions():
    common = load("ai_eval_common")
    answer = SimpleNamespace(
        usage_metadata=SimpleNamespace(
            prompt_token_count=120, candidates_token_count=8, thoughts_token_count=None
        ),
        model_version="model-version-1",
    )

    class Models:
        def generate_content(self, **kwargs):
            return answer

        def embed_content(self, **kwargs):
            raise RuntimeError("down")

    client = common.CountingClient(SimpleNamespace(models=Models()))
    client.models.generate_content(model="m", contents="x")
    client.models.generate_content(model="m", contents="y")
    with pytest.raises(RuntimeError):
        client.models.embed_content(model="e", contents=["a", "b"])

    assert client.usage.as_dict() == {
        "requests": 3,
        "failed_requests": 1,
        "prompt_tokens": 240,
        "output_tokens": 16,
        "embedded_texts": 0,
        "embedded_characters": 0,
        "model_versions": ["model-version-1"],
    }


def test_the_request_budget_stops_the_script_before_the_next_request():
    common = load("ai_eval_common")
    sent: list[str] = []

    class Models:
        def generate_content(self, **kwargs):
            sent.append(kwargs["contents"])
            return SimpleNamespace(usage_metadata=None, model_version=None)

    client = common.CountingClient(SimpleNamespace(models=Models()), max_requests=2)
    client.models.generate_content(model="m", contents="1")
    client.models.generate_content(model="m", contents="2")
    # The app's AI wrappers catch Exception and report "AI service unavailable"; the budget
    # must get through them and stop the script.
    with pytest.raises(SystemExit, match="request budget of 2"):
        try:
            client.models.generate_content(model="m", contents="3")
        except Exception:  # what the wrappers do
            pytest.fail("the budget was caught as a service error")

    assert sent == ["1", "2"]
    assert client.usage.requests == 2
