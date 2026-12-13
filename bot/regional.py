"""Display formatting only. Machine-facing values remain unchanged."""

import re
from datetime import date

_DOTTED = {"de", "lv", "pl", "ru"}
_SLASHED = {"es", "fr", "it"}


def display_date(value: object, lang: str) -> str:
    """Format ISO days and months without guessing ambiguous server dates."""
    text = str(value)
    if lang not in _DOTTED | _SLASHED:
        return text
    match = re.fullmatch(r"(\d{4})-(\d{2})(?:-(\d{2})(?:T\d{2}:\d{2}.*)?)?", text)
    if not match:
        return text
    year, month, day = match.groups()
    try:
        date(int(year), int(month), int(day or 1))
    except ValueError:
        return text
    separator = "." if lang in _DOTTED else "/"
    return separator.join(filter(None, (day, month, year)))
