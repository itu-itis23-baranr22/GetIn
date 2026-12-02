"""Keyword list used when the automatic classification is not available (FR-46).

Moderators maintain the list in the moderation dashboard (WBS-15.1); until the
database exists, an in-memory store with the same interface is used.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from .models import ModerationCategory
from .text import normalize


@dataclass(frozen=True)
class Keyword:
    text: str
    category: ModerationCategory = ModerationCategory.HARASSMENT_OR_HATE


class KeywordStore(Protocol):
    def all(self) -> Iterable[Keyword]: ...


class InMemoryKeywordStore:
    def __init__(self, keywords: Iterable[Keyword] = ()) -> None:
        self._items: dict[str, Keyword] = {}
        for kw in keywords:
            self.add(kw)

    def add(self, keyword: Keyword) -> None:
        key = normalize(keyword.text)
        if not key:
            raise ValueError("A keyword must not be empty.")
        if keyword.category is ModerationCategory.SAFE:
            raise ValueError("A keyword must belong to a category other than safe.")
        self._items[key] = keyword

    def remove(self, text: str) -> None:
        self._items.pop(normalize(text), None)

    def all(self) -> list[Keyword]:
        return list(self._items.values())


def match_keyword(text: str, keywords: Iterable[Keyword]) -> Keyword | None:
    """Return the first keyword found at the start of a word in `text`.

    Matching ignores letter case and Turkish diacritics. A keyword also matches
    when a suffix follows it ("aptal" matches "aptalsın"), because Turkish adds
    suffixes to words; a false match only sends the text to a moderator.
    """
    haystack = normalize(text)
    for kw in keywords:
        needle = normalize(kw.text)
        if needle and re.search(r"(?<!\w)" + re.escape(needle), haystack):
            return kw
    return None
