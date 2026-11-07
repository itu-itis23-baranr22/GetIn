"""Detects text that tries to influence the moderation check (UC-17 E2, NFR-17, US-28-S5).

The AI service is told to ignore such sentences; this guard is a second line of
defence that does not depend on the model: text that addresses the classifier is
always sent to a moderator, even if the model answered "safe".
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
