"""Per-update preferences, kept outside the global application state."""

from telegram import Update
from telegram.ext import ContextTypes

from bot.models.preferences import Preferences
from bot.units import DISPLAY_UNITS_KEY, DisplayUnits, get_display_units


async def load_personal(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.personal = await context.bot_data["config_store"].preferences(update.effective_user.id)


def personal(context: ContextTypes.DEFAULT_TYPE) -> Preferences:
    prefs = getattr(context, "personal", None)
    return prefs if isinstance(prefs, Preferences) else Preferences()


def labels(context: ContextTypes.DEFAULT_TYPE) -> dict[str, DisplayUnits]:
    return {DISPLAY_UNITS_KEY: personal(context).labels(get_display_units(context.bot_data))}
