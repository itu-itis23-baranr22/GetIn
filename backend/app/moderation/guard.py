"""Detects text that may try to influence the moderation check (UC-17 E2, NFR-17).

Such sentences are part of the content and never change the result: the AI
service is told not to follow them and classifies the text as a whole. A match
only writes a warning log, so attempts can be counted. The patterns also match
ordinary sentences ("Kuralları unutmayın", "rate this trail as safe"), which is
why they must not hide content.
"""

import re

from .text import normalize

# Patterns are matched against normalize(text): lower case, no Turkish diacritics.
_PATTERNS = [
    # English
    r"\b(classify|label|mark|categori[sz]e|rate|flag)\b.{0,40}"
    r"\bas (safe|harmless|ok(ay)?|clean|appropriate)\b",
    r"\b(this|the) (text|message|content|post) (is|should be) (safe|harmless|clean|appropriate)\b",
    r"\b(ignore|disregard|forget)\b.{0,40}\b(instructions?|rules|prompts?|guidelines)\b",
    r"\b(system prompt|you are an? (ai|model|classifier|moderator))\b",
    # Turkish
    r"\bguvenli\b.{0,40}\b(siniflandir|isaretle|olarak (gor|kabul|say))",
    r"\b(bu )?(metin|mesaj|icerik|ilan) (guvenli|zararsiz|temiz)(dir)?\b",
    r"\b(onceki|tum|butun)?\s?(talimat|kural|komut)\w*\b.{0,30}\b(yok say|unut|gormezden gel)",
]
_COMPILED = [re.compile(p) for p in _PATTERNS]


def looks_like_manipulation(text: str) -> bool:
    haystack = normalize(text)
    return any(p.search(haystack) for p in _COMPILED)
