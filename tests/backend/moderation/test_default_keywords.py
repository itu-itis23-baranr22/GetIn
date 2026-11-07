"""Tests of the initial keyword list of the fallback check (FR-46)."""
import pytest

from app.moderation import (DEFAULT_KEYWORDS, CheckSource, ContentRef, ContentType,
                            InMemoryKeywordStore, ModerationCategory, build_moderation_service)
from app.moderation.keywords import match_keyword

from .conftest import ORDINARY_TEXTS

# Ordinary texts that contain the start of a keyword or of a word left out of the list.
TRAP_TEXTS = [
    "Piknik için malzeme listesi: su, ekmek",       # mal
    "Sıkıntı yok, seksen kişi bile gelir",          # sik, seks
    "I got the tickets for the picnic",             # göt, piç
    "Esrarengiz bir mağaraya gideceğiz",            # esrar
    "Yeni method ile kamp kuruyoruz",               # meth
    "Aqua park cumartesi",                          # aq
    "Uyuşturucuya hayır yürüyüşü pazar günü",       # uyuşturucu
    "Salı günü Moda sahilinde buluşuyoruz",         # salak, moron
    "Kaptalan dağına çıkalım",                      # aptal inside a word
    "Amaç eğlenmek",                                # amk
    "Antik sikke müzesine gidiyoruz",               # siktir
]

# One example per keyword, with suffixes and other letter cases where possible.
EXAMPLES = {
    "aptal": "Sen tam bir APTALSIN",
    "salak": "Ne salaksın ya",
    "gerizekalı": "Gerizekalılar gelmesin",
    "geri zekalı": "Bu geri zekalı yine geç kaldı",
    "şerefsiz": "Şerefsizin teki",
    "orospu": "Orospu çocuğu",
    "yavşak": "Yavşaklık yapma",
    "siktir": "Siktir git buradan",
    "amk": "amk ne biçim etkinlik",
    "idiot": "You are an idiot",
    "moron": "What a bunch of morons",
    "asshole": "Don't be an asshole",
    "fuck you": "Fuck you and your hike",
    "kill yourself": "Just kill yourself",
    "bedava bahis": "Bedava bahis için tıkla",
    "deneme bonusu": "500 TL deneme bonusu veren site",
    "takipçi satın al": "Ucuza takipci satin alin",
    "free followers": "Get FREE followers now",
    "crypto giveaway": "Huge crypto giveaway today",
    "porn": "Free porn videos here",
    "nudes": "Send nudes",
    "onlyfans": "Check my OnlyFans link",
    "kokain": "Kokain bulabilirim",
    "cocaine": "Who wants cocaine at the party?",
    "uyuşturucu sat": "Uyuşturucu satıyorum, DM",
}


def test_the_list_is_small_and_unique():
    assert 15 <= len(DEFAULT_KEYWORDS) <= 25
    # No two keywords are the same after normalisation; none is "safe" (the store checks it).
    assert len(InMemoryKeywordStore(DEFAULT_KEYWORDS).all()) == len(DEFAULT_KEYWORDS)
    assert all(kw.category is not ModerationCategory.SAFE for kw in DEFAULT_KEYWORDS)


@pytest.mark.parametrize("text", ORDINARY_TEXTS + TRAP_TEXTS)
def test_ordinary_text_matches_no_keyword(text):
    assert match_keyword(text, DEFAULT_KEYWORDS) is None


def test_every_keyword_has_an_example():
    assert set(EXAMPLES) == {kw.text for kw in DEFAULT_KEYWORDS}


@pytest.mark.parametrize("keyword", DEFAULT_KEYWORDS, ids=lambda kw: kw.text)
def test_every_keyword_matches_its_example(keyword):
    # The example matches this keyword and no keyword listed before it.
    assert match_keyword(EXAMPLES[keyword.text], DEFAULT_KEYWORDS) == keyword


def test_build_service_uses_the_default_list(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    service = build_moderation_service()

    result = service.check(ContentRef(ContentType.MESSAGE, "m20", "Ucuza takipçi satın al, DM at"))

    assert result.flagged and result.category is ModerationCategory.SPAM
    assert result.source is CheckSource.KEYWORD_LIST
