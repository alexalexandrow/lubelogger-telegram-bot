import pytest

from bot.i18n import get_text
from bot.regional import display_date


@pytest.mark.parametrize(
    ("lang", "day", "month"),
    [
        ("en", "2024-02-29", "2024-02"),
        *[(code, "29.02.2024", "02.2024") for code in ("ru", "de", "lv", "pl")],
        *[(code, "29/02/2024", "02/2024") for code in ("it", "es", "fr")],
    ],
)
def test_dates(lang: str, day: str, month: str) -> None:
    assert display_date("2024-02-29", lang) == day
    assert day in get_text("saved_correction", lang, vehicle=8, date="2024-02-29")
    assert month in get_text("notify_month", lang, vehicle=8, month="2024-02")


def test_unknown_dates() -> None:
    assert display_date("2024-02-29T14:00:00Z", "lv") == "29.02.2024"
    for text in ("2024", "2024-13", "2023-02-29", "03/04/2026", ""):
        assert display_date(text, "de") == text
