"""The Gemini call of the listing extractor (FR-41, NFR-11).

One request per description, with a JSON answer schema and temperature 0. Any error, timeout,
quota error, refusal or answer that is not a JSON object raises ExtractionUnavailable; the API
then answers 503 and the client falls back to the manual form. A failure that comes back quickly
and may pass (server error, dropped connection, answer that is not JSON) is tried once more.
"""

import json
import logging
import time
from collections.abc import Sequence
from datetime import date
from typing import Any, Protocol

from .models import Answer, CategoryOption, ExtractionUnavailable
from .prompt import build_system_instruction, build_user_content, response_schema

log = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_TIMEOUT_SECONDS = 10.0
# The Gemini API rejects shorter request deadlines with HTTP 400 ("Minimum allowed deadline is
# 10s"); the SDK sends the timeout to the server as the deadline.
MIN_TIMEOUT_SECONDS = 10.0
# The second request is sent only when the first one failed within this time, so that the organizer
# does not wait for two slow requests (NFR-07: 5 seconds in 90% of attempts).
RETRY_WITHIN_SECONDS = 2.0


class UnreadableAnswer(ExtractionUnavailable):
    """The model answered, but not with a JSON object."""


class ListingExtractor(Protocol):
    def extract(
        self, text: str, *, today: date, categories: Sequence[CategoryOption]
    ) -> Answer: ...


def parse_response(raw: str | None) -> Answer:
    """Accept only a JSON object; the values are checked by service.build_draft."""
    if not raw:
        raise UnreadableAnswer("empty answer")
    try:
        data = json.loads(raw)
    # JSONDecodeError is a ValueError. A plain ValueError comes from an integer longer than
    # Python's limit (4300 digits), RecursionError from arrays or objects nested too deep.
    except (ValueError, RecursionError) as exc:
        raise UnreadableAnswer("answer is not JSON") from exc
    if not isinstance(data, dict):
        raise UnreadableAnswer("answer is not a JSON object")
    return data


class GeminiListingExtractor:
    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        client: Any = None,
    ) -> None:
        self.model = model
        if timeout_seconds < MIN_TIMEOUT_SECONDS:
            log.warning(
                "Extraction timeout %gs is below the Gemini API minimum; using %gs.",
                timeout_seconds,
                MIN_TIMEOUT_SECONDS,
            )
            timeout_seconds = MIN_TIMEOUT_SECONDS
        self.timeout_seconds = timeout_seconds
        if client is None:
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=api_key, http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000))
            )
        self._client = client

    def _config(self, today: date, categories: Sequence[CategoryOption]) -> Any:
        from google.genai import types

        return types.GenerateContentConfig(
            system_instruction=build_system_instruction(today, categories),
            response_mime_type="application/json",
            response_schema=response_schema([category.key for category in categories]),
            temperature=0,
        )

    def extract(self, text: str, *, today: date, categories: Sequence[CategoryOption]) -> Answer:
        started = time.monotonic()
        try:
            return self._request(text, today=today, categories=categories)
        except ExtractionUnavailable as exc:
            if not _may_pass(exc) or time.monotonic() - started > RETRY_WITHIN_SECONDS:
                raise
        log.info("AI extraction failed, trying once more")
        return self._request(text, today=today, categories=categories)

    def _request(self, text: str, *, today: date, categories: Sequence[CategoryOption]) -> Answer:
        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=build_user_content(text),
                config=self._config(today, categories),
            )
        except Exception as exc:  # network error, timeout, quota (429), server error
            # The error message is not logged: it may repeat parts of the description.
            status = getattr(exc, "code", None)  # HTTP status of google.genai.errors.APIError
            log.warning(
                "AI extraction unavailable: %s%s",
                type(exc).__name__,
                f" (HTTP {status})" if isinstance(status, int) else "",
            )
            raise ExtractionUnavailable(type(exc).__name__) from exc

        _check_finished(response)
        return parse_response(getattr(response, "text", None))


def _may_pass(exc: ExtractionUnavailable) -> bool:
    """Whether the same request may succeed when it is sent again. Not for HTTP 4xx (quota, wrong
    key), a refused description or an answer that was stopped."""
    if isinstance(exc, UnreadableAnswer):
        return True
    if exc.__cause__ is None:
        return False
    status = getattr(exc.__cause__, "code", None)
    return not (isinstance(status, int) and 400 <= status < 500)


def _check_finished(response: Any) -> None:
    """A refused description (prompt block) or an answer that did not end normally (safety
    stop, token limit, recitation) has no usable values."""
    feedback = getattr(response, "prompt_feedback", None)
    if feedback and getattr(feedback, "block_reason", None):
        log.warning("AI extraction unavailable: description blocked")
        raise ExtractionUnavailable("description blocked")
    candidates = getattr(response, "candidates", None) or []
    reason = getattr(candidates[0], "finish_reason", None) if candidates else None
    if reason is not None and _enum_name(reason) != "STOP":
        log.warning("AI extraction unavailable: answer stopped (%s)", _enum_name(reason))
        raise ExtractionUnavailable("answer stopped")


def _enum_name(value: Any) -> str:
    """Name of an SDK enum member ("SAFETY"); plain strings are returned unchanged."""
    return getattr(value, "name", None) or str(value or "")
