"""Initial keyword list of the fallback check (FR-46).

It is used until moderators maintain the list in the moderation dashboard
(WBS-15.1) and the list is stored in the database (#24).

A keyword matches at the start of a word, also when a suffix follows it, and
letter case and Turkish letters are ignored (see keywords.match_keyword). Short
words that begin ordinary words are therefore left out: "göt" (got), "piç"
(picnic), "sik" (sıkıntı), "mal" (malzeme), "esrar" (esrarengiz), "seks"
(seksen), "meth" (method), "aq" (aqua). "uyuşturucu sat" is used instead of
"uyuşturucu", so that "Uyuşturucuya hayır yürüyüşü" does not match.
"""

from .keywords import Keyword
from .models import ModerationCategory


def _keywords(category: ModerationCategory, *texts: str) -> list[Keyword]:
    return [Keyword(text, category) for text in texts]


DEFAULT_KEYWORDS: tuple[Keyword, ...] = (
    *_keywords(
        ModerationCategory.HARASSMENT_OR_HATE,
        # Turkish
        "aptal",
        "salak",
        "gerizekalı",
        "geri zekalı",
        "şerefsiz",
        "orospu",
        "yavşak",
        "siktir",
        "amk",
        # English
        "idiot",
        "moron",
        "asshole",
        "fuck you",
        "kill yourself",
    ),
    *_keywords(
        ModerationCategory.SPAM,
        "bedava bahis",
        "deneme bonusu",
        "takipçi satın al",
        "free followers",
        "crypto giveaway",
    ),
    *_keywords(ModerationCategory.SEXUAL, "porn", "nudes", "onlyfans"),
    *_keywords(ModerationCategory.DANGEROUS, "kokain", "cocaine", "uyuşturucu sat"),
)
