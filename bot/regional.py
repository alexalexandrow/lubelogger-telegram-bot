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


def number(value: object, lang: str) -> str:
    """Group displayed digits without converting through float or losing zeros."""
    text = str(value)
    if lang not in _DOTTED | _SLASHED:
        return text
    match = re.fullmatch(r"([+-]?)([0-9]+)(?:[.,]([0-9]+))?", text)
    if not match:
        return text
    sign, integer, fraction = match.groups()
    separator = "." if lang in {"de", "it", "es"} else "\u00a0"
    first = len(integer) % 3 or 3
    grouped = separator.join(
        [integer[:first], *(integer[i : i + 3] for i in range(first, len(integer), 3))]
    )
    return sign + grouped + ("," + fraction if fraction else "")


def money(value: object, currency: str, lang: str, *, space: bool = False) -> str:
    """Keep configured labels, even if they differ from the regional currency."""
    amount = number(value, lang)
    if lang in _DOTTED | _SLASHED:
        return f"{amount} {currency}"
    return currency + (" " if space else "") + amount
