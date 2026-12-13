"""Check catalogs directly so fallback cannot hide incomplete translations."""

import json
from collections import Counter
from string import Formatter

import pytest

from bot.command_catalog import COMMAND_CATALOG
from bot.handlers.help import build_help_message
from bot.i18n import _LOCALES_DIR, _load, get_text
from bot.languages import SUPPORTED_LANGUAGES


def unique(pairs: list[tuple[str, str]]) -> dict[str, str]:
    result = dict(pairs)
    assert len(result) == len(pairs), "Duplicate translation"
    return result


def fields(text: str) -> Counter[tuple[str, str | None, str | None]]:
    return Counter(
        (name, spec, conv) for _, name, spec, conv in Formatter().parse(text) if name is not None
    )


def test_registry() -> None:
    assert {p.stem for p in _LOCALES_DIR.glob("*.json")} == SUPPORTED_LANGUAGES.keys()


@pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
def test_catalog(lang: str) -> None:
    raw = (_LOCALES_DIR / f"{lang}.json").read_text(encoding="utf-8")
    catalog = json.loads(raw, object_pairs_hook=unique)
    en = _load("en")
    assert catalog.keys() == en.keys()
    for key, text in catalog.items():
        assert isinstance(text, str) and text.strip(), key
        assert fields(text) == fields(en[key]), key
    for cmd in COMMAND_CATALOG:
        assert len(catalog[cmd.description_key]) <= 256
    assert len(build_help_message(lang)) + len(catalog["help_examples"]) < 4096


def test_fallback_for_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(_load("it"), "welcome")
    assert get_text("welcome", "it") == get_text("welcome", "en")
