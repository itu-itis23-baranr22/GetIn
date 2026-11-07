import pytest

from app.moderation import (ClassifierUnavailable, InMemoryKeywordStore, InMemoryModerationQueue,
                            Keyword, ModerationCategory, ModerationService)


class FakeClassifier:
    """Stands in for the AI service in tests (no network, no API key)."""

    def __init__(self, answers: dict[str, ModerationCategory] | None = None,
                 default: ModerationCategory = ModerationCategory.SAFE, unavailable: bool = False):
        self.answers = answers or {}
        self.default = default
        self.unavailable = unavailable
        self.calls: list[str] = []

    def classify(self, text: str) -> ModerationCategory:
        self.calls.append(text)
        if self.unavailable:
            raise ClassifierUnavailable("service down")
        for fragment, category in self.answers.items():
            if fragment in text:
                return category
        return self.default


@pytest.fixture
def keywords():
    return InMemoryKeywordStore([
        Keyword("aptal", ModerationCategory.HARASSMENT_OR_HATE),
        Keyword("bedava bahis", ModerationCategory.SPAM),
    ])


@pytest.fixture
def queue():
    return InMemoryModerationQueue()


@pytest.fixture
def make_service(keywords, queue):
    def _make(classifier=None):
        return ModerationService(classifier, keywords, queue)
    return _make
