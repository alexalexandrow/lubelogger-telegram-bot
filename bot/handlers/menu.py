"""Dispatch private inline menu actions to the corresponding command."""

from telegram import Update
from telegram.constants import ChatType
from telegram.ext import ContextTypes

from bot.handlers.help import help_command, help_example
from bot.handlers.preferences import preference_action, settings_command
from bot.handlers.query import last_command, queue_command, status_command, vehicle_card
from bot.handlers.records import cancel_record
from bot.handlers.settings import lang_command, start_command
from bot.handlers.vehicle import vehicle_command

_ACTIONS = {
    "home": start_command,
    "settings": settings_command,
    "card": vehicle_card,
    "cancel": cancel_record,
    "vehicle": vehicle_command,
    "lang": lang_command,
    "status": status_command,
    "queue": queue_command,
    "help": help_command,
}


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    if (
        update.effective_chat.type != ChatType.PRIVATE
        or update.effective_user.id not in context.bot_data.get("allowed_user_ids", ())
    ):
        return
    action = query.data.partition(":")[2]
    if action.startswith("pref:"):
        await preference_action(update, context, action[5:])
    elif action.startswith("example:"):
        await help_example(update, context, action.removeprefix("example:"))
    elif action in ("fuel", "odo"):
        context.args = [action]
        await last_command(update, context)
    elif action in _ACTIONS:
        await _ACTIONS[action](update, context)
