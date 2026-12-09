"""Moderation queue (ModerationCase in the domain model; FR-45, FR-48).

Flagged content is only queued, never deleted (US-28-S4); moderators restore or
remove it from the dashboard (WBS-15.1). The in-memory queue is replaced by a
database repository with the same interface when the data model is implemented.
"""

import itertools
from datetime import UTC, datetime
from typing import Protocol

from .models import CaseStatus, CheckSource, ContentType, ModerationCase, ModerationCategory


class ModerationQueue(Protocol):
    def flag(
        self,
        content_type: ContentType,
        content_id: str,
        category: ModerationCategory,
        source: CheckSource,
    ) -> ModerationCase: ...

    def get(self, case_id: str) -> ModerationCase | None: ...

    def open_cases(self) -> list[ModerationCase]: ...


class InMemoryModerationQueue:
    def __init__(self) -> None:
        self._cases: dict[str, ModerationCase] = {}
        self._ids = itertools.count(1)

    def flag(
        self,
        content_type: ContentType,
        content_id: str,
        category: ModerationCategory,
        source: CheckSource,
    ) -> ModerationCase:
        # One open case per piece of content (DR-10): a new flag updates the existing case.
        for case in self._cases.values():
            if (
                case.status is CaseStatus.OPEN
                and case.content_type is content_type
                and case.content_id == content_id
            ):
                case.category, case.source = category, source
                return case
        case = ModerationCase(
            case_id=str(next(self._ids)),
            content_type=content_type,
            content_id=content_id,
            category=category,
            source=source,
        )
        self._cases[case.case_id] = case
        return case

    def get(self, case_id: str) -> ModerationCase | None:
        return self._cases.get(case_id)

    def open_cases(self) -> list[ModerationCase]:
        return [c for c in self._cases.values() if c.status is CaseStatus.OPEN]


class PendingRecheckStore(Protocol):
    """Tracks content published after a keyword-only check while Gemini was unavailable (#112)."""

    def add(self, content_type: ContentType, content_id: str) -> None: ...

    def remove(self, content_type: ContentType, content_id: str) -> None: ...

    def count(self) -> int: ...


class InMemoryPendingRecheckStore:
    def __init__(self) -> None:
        self._items: dict[tuple[ContentType, str], datetime] = {}

    def add(self, content_type: ContentType, content_id: str) -> None:
        key = (content_type, content_id)
        if key not in self._items:
            self._items[key] = datetime.now(UTC)

    def remove(self, content_type: ContentType, content_id: str) -> None:
        self._items.pop((content_type, content_id), None)

    def count(self) -> int:
        return len(self._items)

    def all(self) -> list[tuple[ContentType, str]]:
        return list(self._items)
