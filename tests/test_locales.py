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


@pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
def test_font_coverage(lang: str) -> None:
    from reportlab.pdfbase.ttfonts import TTFont

    for face in ("DejaVuSans", "DejaVuSans-Bold"):
        font = TTFont(face, str(_LOCALES_DIR.parent / "fonts" / (face + ".ttf")))
        letters = {c for value in _load(lang).values() for c in value if c.isalpha()}
        assert not {c for c in letters if not font.face.charToGlyph.get(ord(c))}


@pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
def test_typed_answers(lang: str) -> None:
    from bot.handlers.fuel import _parse_yes_no

    for key, expected in [("fuel_yes_button", True), ("fuel_no_button", False)]:
        assert _parse_yes_no(get_text(key, lang).split()[-1].upper(), lang) is expected


@pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
def test_button_labels(lang: str) -> None:
    for key, label in _load(lang).items():
        if key.startswith(("menu_", "add_")) or key.endswith("_button"):
            assert len(label) <= 32, key
