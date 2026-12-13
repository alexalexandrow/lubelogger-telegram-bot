"""Per-update preferences, kept outside the global application state."""

from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import Application, ContextTypes

from bot.languages import detect_language
from bot.models.preferences import Preferences
from bot.models.validators import personal_zone
from bot.units import DISPLAY_UNITS_KEY, DisplayUnits, get_display_units


class PersonalApplication(Application):
    """Limit the record calendar to one update, including on dispatch errors."""

    __slots__ = ()

    async def process_update(self, update: object) -> None:
        token = personal_zone.set(None)
        try:
            await super().process_update(update)
        finally:
            personal_zone.reset(token)


async def load_personal(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    context.personal = await context.bot_data["config_store"].preferences(
        user.id, initial_language=detect_language(user.language_code)
    )
    zone = personal(context).timezone
    personal_zone.set(ZoneInfo(zone) if zone else None)


def personal(context: ContextTypes.DEFAULT_TYPE) -> Preferences:
    prefs = getattr(context, "personal", None)
    return prefs if isinstance(prefs, Preferences) else Preferences()


def labels(context: ContextTypes.DEFAULT_TYPE) -> dict[str, DisplayUnits]:
    return {DISPLAY_UNITS_KEY: personal(context).labels(get_display_units(context.bot_data))}
