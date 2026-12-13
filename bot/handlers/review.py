"""Private record preview and review actions."""

from bot.i18n import get_text
from bot.models.draft import Draft
from bot.units import DisplayUnits


def preview(draft: Draft, lang: str, units: DisplayUnits) -> str:
    title = get_text(
        "review_title", lang, kind=get_text("add_" + draft.kind, lang), vehicle=draft.vehicle
    )
    lines = [title, ""]
    for field, value in draft.record().model_dump().items():
        if isinstance(value, bool):
            value = get_text("fuel_yes_button" if value else "fuel_no_button", lang)
        elif field == "odometer":
            value = f"{value} {units.distance}"
        elif field == "liters":
            value = f"{value} {units.volume}"
        elif field == "cost":
            value = f"{units.currency}{value}"
        lines.append(f"{get_text('field_' + field, lang)} · {value}")
    return "\n".join(lines)
