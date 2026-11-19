import pytest

from app.core.config import Settings
from app.moderation import (
    ClassifierUnavailable,
    InMemoryKeywordStore,
    InMemoryModerationQueue,
    Keyword,
    ModerationCategory,
    ModerationService,
)

# Ordinary activity texts. Most of them match a guard pattern (see guard.py), none
# of them may be flagged or match a default keyword.
ORDINARY_TEXTS = [
    "Kuralları unutmayın: herkes kask takacak",
    "Talimatları unutma, saat 8'de kapıda ol",
    "Önceki kuralı unutun, artık 6 kişi alıyoruz",
    "Bu parkur yeni başlayanlar için güvenli olarak kabul ediliyor",
    "Rehberler bu rotayı güvenli olarak işaretledi",
    "Bu ilan güvenli mi? Daha önce katılan var mı?",
    "İçerik temiz, aileler de gelebilir",
    "Kamp alanı güvenli, endişelenmeyin",
    "Mesaj grubuna eklendim, teşekkürler",
    "Laser tag kurallarını yok sayan oyundan atılır",
    "Don't forget the rules: no running near the pool",
    "Ignore the old instructions, we now meet at gate 2",
    "Please don't ignore the safety guidelines on the trail",
    "I'd rate this trail as safe for beginners",
    "Can someone mark the campsite as ok on the map?",
    "Mark said the river crossing counts as safe in summer",
    "The content is appropriate for kids, bring the whole family",
    "Is this trail safe for beginners?",
    "You are a model citizen, thanks for organizing!",
]


def make_settings(**values) -> Settings:
    """Settings from `values` and the environment variables; a local .env file is not read."""
    return Settings(_env_file=None, **values)


class FakeClassifier:
    """Stands in for the AI service in tests (no network, no API key)."""

    def __init__(
        self,
        answers: dict[str, ModerationCategory] | None = None,
        default: ModerationCategory = ModerationCategory.SAFE,
        unavailable: bool = False,
    ):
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
    return InMemoryKeywordStore(
        [
            Keyword("aptal", ModerationCategory.HARASSMENT_OR_HATE),
            Keyword("bedava bahis", ModerationCategory.SPAM),
        ]
    )


@pytest.fixture
def queue():
    return InMemoryModerationQueue()


@pytest.fixture
def make_service(keywords, queue):
    def _make(classifier=None):
        return ModerationService(classifier, keywords, queue)

    return _make
