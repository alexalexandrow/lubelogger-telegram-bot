"""Shared Telegram locale registry. Keys are stable backup identifiers."""

SUPPORTED_LANGUAGES = {
    "en": "English",
    "it": "Italiano",
    "ru": "Русский",
    "lv": "Latviešu",
    "de": "Deutsch",
    "pl": "Polski",
    "es": "Español",
    "fr": "Français",
}


def detect_language(code: str | None) -> str:
    """Map a Telegram language tag to a supported base language."""
    base = (code or "").strip().lower().replace("_", "-").partition("-")[0]
    return base if base in SUPPORTED_LANGUAGES else "en"
