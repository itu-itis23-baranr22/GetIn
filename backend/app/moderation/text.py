"""Text normalisation shared by the keyword list and the manipulation guard."""

import re
import unicodedata

# Turkish dotted/dotless i would otherwise not match in lower case ("İ".lower() == "i̇").
_TURKISH_I = str.maketrans({"İ": "i", "I": "i", "ı": "i"})
_SPACES = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Lower case, without diacritics (ş→s, ğ→g, ü→u …) and with single spaces.

    Users often write Turkish without Turkish letters, so "küfür" and "kufur"
    must match the same keyword.
    """
    text = text.translate(_TURKISH_I).casefold()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return _SPACES.sub(" ", text).strip()
