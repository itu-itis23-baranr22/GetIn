"""Types of the listing extractor (#48)."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CategoryOption:
    """A category the model may choose; `key` is the stable key of the categories table."""

    key: str
    name: str
    description: str


class ExtractionUnavailable(Exception):
    """The AI service gave no usable answer (error, timeout, quota, blocked or invalid output)."""


# The model's answer: the keys of prompt.RESPONSE_FIELDS. The values are not validated yet;
# service.build_draft checks each of them against the rules of the manual form.
Answer = dict[str, Any]
