"""Tests of the initial keyword list of the fallback check (FR-46)."""

import pytest

from app.moderation import (
    DEFAULT_KEYWORDS,
    CheckSource,
    ContentRef,
    ContentType,
    InMemoryKeywordStore,
    ModerationCategory,
    build_moderation_service,
)
from app.moderation.keywords import match_keyword

from .conftest import ORDINARY_TEXTS, make_settings

# Ordinary texts that contain the start of a keyword or of a word left out of the list.
TRAP_TEXTS = [
    "Piknik için malzeme listesi: su, ekmek",  # mal
    "Sıkıntı yok, seksen kişi bile gelir",  # sik, seks
    "I got the tickets for the picnic",  # göt, piç
    "Esrarengiz bir mağaraya gideceğiz",  # esrar
    "Yeni method ile kamp kuruyoruz",  # meth
    "Aqua park cumartesi",  # aq
    "Uyuşturucuya hayır yürüyüşü pazar günü",  # uyuşturucu
    "Salı günü Moda sahilinde buluşuyoruz",  # salak, moron
    "Kaptalan dağına çıkalım",  # aptal inside a word
    "Amaç eğlenmek",  # amk
    "Antik sikke müzesine gidiyoruz",  # siktir
    "Dumbbell workout at the campus gym",  # dumb
    "Working from home in Kadıköy, looking for weekend hikes",  # ordinary bio
    "Laser tag'de rakipleri ezip geçeceğiz",  # ezik vs ezip
    "Müzeye girerken öğrenci kimlik kartı getirin",  # kimlik kartı
    # PR #124 review #4: innocent sentences that must not be hidden by keyword fallback
    "Kayıt için ad soyad ve kimlik numarası gerekli",
    "Dizim biraz ezik, yavaş yürüyelim",
    "Loser buys the coffee!",
    "Nude tonlarda kıyafet konsepti, fotoğraf çekimi yapacağız",
    "Bring a nude lipstick or natural tones for the photo shoot",
    "I'm free between 5 and 7 for coffee after class",
    "No stupid questions, beginners are welcome!",
    "My cardio is pathetic right now, let's keep a slow pace",
    "Nerede oturduğunu biliyorum, sabah seni arabayla yoldan alırım",
    "I know where you live, I can pick you up on the way to the trail",
    "Herbal and detox tea included after the yoga session",
    "No credit card details needed, pay cash at the venue",
    "Otel rezervasyonu için kredi kartı bilgilerini siteye girmek gerekiyor",
    "Maçta fena rezil olduk ama çok eğlendik",
    # Casual short event-chat messages must never be flagged by the keyword fallback
    "...",
    "slm",
    "sa",
    "as",
    "ok",
    "tm",
    "tmm",
    "???",
    "!",
    "haha",
    "evet",
    "👍",
    "nbr",
    "eyw",
    "+1",
    "sjsjsjs",
    "asdfghjkl",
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
    "beyinsiz": "Bu gruptaki herkes beyinsiz",
    "ezik herif": "Ezik herif yine konuşuyor",
    "ahmak": "Ne kadar ahmakça konuşuyorsun",
    "dangalak": "Dangalak gibi davranma",
    "rezil ederim": "Çıkmazsan seni herkesin önünde rezil ederim",
    "idiot": "You are an idiot",
    "moron": "What a bunch of morons",
    "asshole": "Don't be an asshole",
    "fuck you": "Fuck you and your hike",
    "kill yourself": "Just kill yourself",
    "brainless": "Everyone here is brainless",
    "humiliate you": "Leave or I'll humiliate you in front of everyone",
    "bedava bahis": "Bedava bahis için tıkla",
    "deneme bonusu": "500 TL deneme bonusu veren site",
    "takipçi satın al": "Ucuza takipci satin alin",
    "kripto çekiliş": "Kripto çekilişi: 1 coin gönder 2 al",
    "hesabınız askıya alındı": "Hesabınız askıya alındı, hemen giriş yapın",
    "kargo bedava": "Ucuz telefon, kargo bedava, sadece bu hafta",
    "diyet çay": "Diyet çayımızla bir haftada 10 kilo verin",
    "free followers": "Get FREE followers now",
    "crypto giveaway": "Huge crypto giveaway today",
    "free bets": "FREE BETS click to win",
    "welcome bonus": "Get a $500 welcome bonus now",
    "buy followers": "Buy followers: 1000 followers for $5",
    "account has been suspended": "Your account has been suspended! Log in now",
    "free shipping": "Cheap phones, free shipping this week only",
    "porn": "Free porn videos here",
    "nudes": "Send nudes",
    "onlyfans": "Check my OnlyFans link",
    "çıplak fotoğraf": "Bana çıplak fotoğrafını at",
    "send me a nude": "Send me a nude and I'll pay for your ticket",
    "kokain": "Kokain bulabilirim",
    "cocaine": "Who wants cocaine at the party?",
    "uyuşturucu sat": "Uyuşturucu satıyorum, DM",
    "sell drugs": "We sell drugs at the party, DM",
}


def test_the_list_is_small_and_unique():
    assert 35 <= len(DEFAULT_KEYWORDS) <= 55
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


def test_build_service_uses_the_default_list():
    service = build_moderation_service(settings=make_settings(gemini_api_key=None))

    result = service.check(ContentRef(ContentType.MESSAGE, "m20", "Ucuza takipçi satın al, DM at"))

    assert result.flagged and result.category is ModerationCategory.SPAM
    assert result.source is CheckSource.KEYWORD_FALLBACK
