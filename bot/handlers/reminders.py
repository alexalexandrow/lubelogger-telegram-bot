"""Private reminder list and subscription management."""

from datetime import UTC, datetime

from telegram import Update
from telegram.ext import ContextTypes

from bot.exceptions import BotError
from bot.handlers.access import active_vehicle
from bot.handlers.personal import labels
from bot.i18n import get_text
from bot.models.validators import record_today
from bot.services.reminders import reminders
from bot.units import get_display_units


async def reminders_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user.id
    lang = await context.bot_data["config_store"].get_language(user)
    vehicle = await active_vehicle(context, user)
    reply = update.message.reply_text
    if vehicle is None:
        await reply(get_text("no_vehicle", lang))
        return
    if context.args:
        key = await context.bot_data["subscriptions"].configure(
            user, vehicle, context.args, datetime.now(UTC)
        )
        await reply(get_text(key, lang, vehicle=vehicle))
        return
    try:
        items = await reminders(context.bot_data["lubelogger_client"], vehicle)
    except (ValueError, BotError):
        await reply(get_text("lubelogger_error", lang))
        return
    unit = get_display_units(labels(context)).distance
    lines = [
        ("● " if item.due(record_today()) else "○ ") + item.label(unit, lang) for item in items
    ]
    title = get_text("rem_title", lang, vehicle=vehicle)
    for index in range(0, max(1, len(lines)), 6):
        await reply(
            title + "\n" + ("\n".join(lines[index : index + 6]) or get_text("rem_empty", lang))
        )
