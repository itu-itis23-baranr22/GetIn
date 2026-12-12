"""Shared helpers of the AI evaluation scripts (#53, WBS-3.2): settings, retries, request counts.

- load_settings(): the app settings, from an explicit .env file if one is given (for example the
  .env of another checkout of the repository). The key is never printed.
- call_with_backoff(): retries a call that failed because of the service (quota, server error,
  timeout) with the backoff of the background job (services/listing_embeddings.Backoff).
- CountingClient: wraps a google-genai client and counts requests, tokens and model versions;
  with max_requests (--max-requests) it stops the script before a request over that budget.
"""

import argparse
import json
import math
import os
import statistics
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.services.listing_embeddings import Backoff

RETRIES = 3
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
# A run stops after this many samples in a row without an answer (quota spent, service down),
# so that a broken key or an outage does not use up the request budget with retries.
STOP_AFTER_UNAVAILABLE = 5


def load_settings(env_file: Path | None) -> Settings:
    """Settings as the app reads them; with `env_file`, from that file instead of the default
    .env locations (environment variables still win, as in the app)."""
    if env_file is None:
        return get_settings()
    if not env_file.is_file():
        raise SystemExit(f"--env-file {env_file} does not exist")
    return Settings(_env_file=(env_file,))


def gemini_client(api_key: str, timeout_seconds: float) -> Any:
    """A google-genai client configured like the app's (the timeout is the request deadline)."""
    from google import genai
    from google.genai import types

    return genai.Client(
        api_key=api_key, http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000))
    )


def is_retryable(exc: BaseException) -> bool:
    """True when the service failed (quota, server error, timeout, connection), not the answer."""
    cause = exc.__cause__
    if cause is None:
        return False
    status = getattr(cause, "code", None) or getattr(cause, "status_code", None)
    if isinstance(status, int):
        return status in RETRYABLE_STATUS
    name = type(cause).__name__
    return "Timeout" in name or "Connect" in name


def status_of(exc: BaseException) -> int | None:
    cause = exc.__cause__
    status = getattr(cause, "code", None) or getattr(cause, "status_code", None)
    return status if isinstance(status, int) else None


def call_with_backoff[T](
    call: Callable[[], T],
    *,
    unavailable: type[Exception] | tuple[type[Exception], ...],
    delay: float,
    retries: int = RETRIES,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """`call()`; a retryable `unavailable` error is tried again after delay × the runs that
    Backoff would skip (1, 2, 4 …; ten times as many after HTTP 429)."""
    backoff = Backoff()
    for attempt in range(retries + 1):
        try:
            result = call()
        except unavailable as exc:
            if attempt == retries or not is_retryable(exc):
                raise
            backoff.failed(quota_exceeded=status_of(exc) == 429)
            sleep(max(delay, 1.0) * backoff.runs_to_skip)
        else:
            backoff.succeeded()
            return result
    raise AssertionError("unreachable")


def timed_call_with_backoff[T](
    call: Callable[[], T],
    *,
    unavailable: type[Exception] | tuple[type[Exception], ...],
    delay: float,
    retries: int = RETRIES,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[T, float, int]:
    """call_with_backoff() that also returns the seconds of the answered attempt and the number
    of attempts. The app does not retry, so a user waits for one attempt: that is the time that
    counts for NFR-07; the waits between retries are not included."""
    durations: list[float] = []

    def attempt() -> T:
        started = time.perf_counter()
        try:
            return call()
        finally:
            durations.append(time.perf_counter() - started)

    result = call_with_backoff(
        attempt, unavailable=unavailable, delay=delay, retries=retries, sleep=sleep
    )
    return result, durations[-1], len(durations)


@dataclass
class Usage:
    requests: int = 0
    failed_requests: int = 0
    prompt_tokens: int = 0
    output_tokens: int = 0
    embedded_texts: int = 0
    embedded_characters: int = 0
    model_versions: set[str] = field(default_factory=set)

    def as_dict(self) -> dict:
        return {
            "requests": self.requests,
            "failed_requests": self.failed_requests,
            "prompt_tokens": self.prompt_tokens,
            "output_tokens": self.output_tokens,
            "embedded_texts": self.embedded_texts,
            "embedded_characters": self.embedded_characters,
            "model_versions": sorted(self.model_versions),
        }


def _log_request(kind: str) -> None:
    """With AI_EVAL_LEDGER set, every request is also appended to that file (one line each), so
    that the requests of several runs can be added up."""
    ledger = os.environ.get("AI_EVAL_LEDGER")
    if ledger:
        with open(ledger, "a", encoding="utf-8") as file:
            file.write(f"{datetime.now(UTC).isoformat(timespec='seconds')} {kind}\n")


class RequestBudgetSpent(SystemExit):
    """The next request would exceed --max-requests. A SystemExit, so that the app's AI wrappers,
    which turn every Exception into "AI service unavailable", let it through and the script
    stops; the runs that finished are already written (--output)."""


class _CountingModels:
    def __init__(self, models: Any, usage: Usage, max_requests: int | None) -> None:
        self._models = models
        self._usage = usage
        self._max_requests = max_requests

    def _count(self, kind: str) -> None:
        if self._max_requests is not None and self._usage.requests >= self._max_requests:
            raise RequestBudgetSpent(
                f"The request budget of {self._max_requests} (--max-requests) is spent; stopping "
                "before the next request."
            )
        self._usage.requests += 1
        _log_request(kind)

    def generate_content(self, **kwargs: Any) -> Any:
        self._count(f"generate {kwargs.get('model')}")
        try:
            response = self._models.generate_content(**kwargs)
        except Exception:
            self._usage.failed_requests += 1
            raise
        meta = getattr(response, "usage_metadata", None)
        self._usage.prompt_tokens += getattr(meta, "prompt_token_count", None) or 0
        self._usage.output_tokens += getattr(meta, "candidates_token_count", None) or 0
        self._usage.output_tokens += getattr(meta, "thoughts_token_count", None) or 0
        version = getattr(response, "model_version", None)
        if version:
            self._usage.model_versions.add(str(version))
        return response

    def embed_content(self, **kwargs: Any) -> Any:
        self._count(f"embed {kwargs.get('model')}")
        contents = kwargs.get("contents") or []
        if isinstance(contents, str):
            contents = [contents]
        try:
            response = self._models.embed_content(**kwargs)
        except Exception:
            self._usage.failed_requests += 1
            raise
        self._usage.embedded_texts += len(contents)
        self._usage.embedded_characters += sum(len(text) for text in contents)
        return response


class CountingClient:
    """Stands in for google.genai.Client: `client.models` is counted, nothing else is used."""

    def __init__(
        self, client: Any, usage: Usage | None = None, *, max_requests: int | None = None
    ) -> None:
        # Keep the client itself: once it is garbage collected, its HTTP connection is closed and
        # every request through `client.models` fails.
        self._client = client
        self.usage = usage or Usage()
        self.models = _CountingModels(client.models, self.usage, max_requests)


def add_max_requests_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--max-requests",
        type=int,
        help="request budget: stop before a request over it (retries included)",
    )


# ───────── metrics ─────────


def ratio(part: float, whole: float) -> float | None:
    return part / whole if whole else None


def f1(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None:
        return None
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def p90(values: Sequence[float]) -> float:
    """Nearest-rank 90th percentile."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.9 * len(ordered)) - 1)]


def mean_and_sd(values: Sequence[float]) -> tuple[float, float]:
    """Mean and sample standard deviation (0 for a single value)."""
    values = [v for v in values if v is not None]
    if not values:
        return math.nan, math.nan
    return statistics.fmean(values), statistics.stdev(values) if len(values) > 1 else 0.0


def percent(value: float | None) -> str:
    return "n/a" if value is None or math.isnan(value) else f"{100 * value:.1f}%"


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
