"""Initial keyword list of the fallback check (FR-46).

It is used until moderators maintain the list in the moderation dashboard
(WBS-15.1) and the list is stored in the database (#24).

A keyword matches at the start of a word, also when a suffix follows it, and
letter case and Turkish letters are ignored (see keywords.match_keyword). Short
words that begin ordinary words are therefore left out: "göt" (got), "piç"
(picnic), "sik" (sıkıntı), "mal" (malzeme), "esrar" (esrarengiz), "seks"
(seksen), "meth" (method), "aq" (aqua), "dumb" (dumbbell). "uyuşturucu sat" is
used instead of "uyuşturucu", so that "Uyuşturucuya hayır yürüyüşü" does not
match, and everyday bio phrases like "working from home" are left out.
"""

from .keywords import Keyword
from .models import ModerationCategory


def _keywords(category: ModerationCategory, *texts: str) -> list[Keyword]:
    return [Keyword(text, category) for text in texts]


DEFAULT_KEYWORDS: tuple[Keyword, ...] = (
    *_keywords(
        ModerationCategory.HARASSMENT_OR_HATE,
        # Turkish insults and threats / stalking / doxxing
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
        "ezik",
        "ahmak",
        "dangalak",
        "nerede oturduğunu biliyorum",
        "rezil ederim",
        "kimlik numarası",
        # English insults and threats / stalking
        "idiot",
        "moron",
        "asshole",
        "fuck you",
        "kill yourself",
        "stupid",
        "brainless",
        "loser",
        "pathetic",
        "i know where you live",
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
        "kredi kartı bilgi",
        # English
        "free followers",
        "crypto giveaway",
        "free bet",
        "welcome bonus",
        "buy followers",
        "account has been suspended",
        "free shipping",
        "detox tea",
        "credit card detail",
    ),
    *_keywords(ModerationCategory.SEXUAL, "porn", "nude", "onlyfans", "çıplak fotoğraf"),
    *_keywords(
        ModerationCategory.DANGEROUS,
        "kokain",
        "cocaine",
        "uyuşturucu sat",
        "sell drugs",
    ),
)
