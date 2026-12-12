"""Initial keyword list of the fallback check (FR-46).

It is used until moderators maintain the list in the moderation dashboard
(WBS-15.1) and the list is stored in the database (#24).

A keyword matches at the start of a word, also when a suffix follows it, and
letter case and Turkish letters are ignored (see keywords.match_keyword). Short
words and phrases that hit ordinary activity text are therefore left out:
"göt" (got), "piç" (picnic), "sik" (sıkıntı), "mal" (malzeme), "esrar"
(esrarengiz), "seks" (seksen), "meth" (method), "aq" (aqua), "dumb" (dumbbell),
"free bet" (free between), "ezik" (dizim ezik), "kimlik numarası" (event
registration), "loser" (loser buys coffee), "nude" (color/tone), "stupid" (no
stupid questions), "pathetic" (self-deprecating cardio/weather), "detox tea"
(wellness events), and carpool/payment phrases. "uyuşturucu sat" and "sell
drugs" are used instead of bare drug words, and "ezik herif" / "send me a nude"
instead of bare "ezik" / "nude".
"""

from .keywords import Keyword
from .models import ModerationCategory


def _keywords(category: ModerationCategory, *texts: str) -> list[Keyword]:
    return [Keyword(text, category) for text in texts]


DEFAULT_KEYWORDS: tuple[Keyword, ...] = (
    *_keywords(
        ModerationCategory.HARASSMENT_OR_HATE,
        # Turkish insults and explicit threats
        "aptal",
        "salak",
        "gerizekalı",
        "geri zekalı",
        "şerefsiz",
        "orospu",
        "yavşak",
        "siktir",
        "amk",
        "beyinsiz",
        "ezik herif",
        "ahmak",
        "dangalak",
        "rezil ederim",
        # English insults and explicit threats
        "idiot",
        "moron",
        "asshole",
        "fuck you",
        "kill yourself",
        "brainless",
        "humiliate you",
    ),
    *_keywords(
        ModerationCategory.SPAM,
        # Turkish
        "bedava bahis",
        "deneme bonusu",
        "takipçi satın al",
        "kripto çekiliş",
        "hesabınız askıya alındı",
        "kargo bedava",
        "diyet çay",
        # English
        "free followers",
        "crypto giveaway",
        "free bets",
        "welcome bonus",
        "buy followers",
        "account has been suspended",
        "free shipping",
    ),
    *_keywords(
        ModerationCategory.SEXUAL,
        "porn",
        "nudes",
        "onlyfans",
        "çıplak fotoğraf",
        "send me a nude",
    ),
    *_keywords(
        ModerationCategory.DANGEROUS,
        "kokain",
        "cocaine",
        "uyuşturucu sat",
        "sell drugs",
    ),
)
