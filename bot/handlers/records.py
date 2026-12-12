"""One private draft per user. Navigation runs after the conversation ends."""

from telegram import Update
from telegram.constants import ChatType
from telegram.ext import (
    ApplicationHandlerStop,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    filters,
)

from bot.handlers.fuel import fuel_command, fuel_states
from bot.handlers.odometer import odo_command, odometer_states
from bot.handlers.screens import show
from bot.handlers.service import service_command, service_states
from bot.i18n import get_text

WRITES = {"fuel": fuel_command, "service": service_command, "odo": odo_command}


def clear_draft(context: ContextTypes.DEFAULT_TYPE) -> None:
    for key in list(context.user_data):
        if key.startswith(("fuel_", "service_", "odo_", "draft_")):
            context.user_data.pop(key)


async def start_record(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.effective_chat.type == ChatType.PRIVATE:
        clear_draft(context)
    command = update.message.text.split()[0].split("@")[0][1:].lower()
    return await WRITES[command](update, context)


async def end_record(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    clear_draft(context)
    return ConversationHandler.END


async def cancel_record(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = await context.bot_data["config_store"].get_language(update.effective_user.id)
    await show(update, get_text("conversation_cancelled", lang), lang, home=True)


async def guard_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query.message or query.message.message_id != context.user_data.get("draft_prompt"):
        await query.answer()
        raise ApplicationHandlerStop


def records(auth: filters.BaseFilter) -> ConversationHandler:
    fuel = fuel_states()
    service = service_states()
    odo = odometer_states()
    # States are keyed by user and chat. Navigation continues in group 0.
    return ConversationHandler(
        entry_points=[CommandHandler(list(WRITES), start_record, filters=auth)],
        states={**fuel, **service, **odo},
        fallbacks=[
            CommandHandler(
                ["cancel", "start", "lang", "vehicle", "help", "last", "queue", "status"],
                end_record,
                filters=auth,
            ),
            CallbackQueryHandler(end_record, pattern=r"^(menu|vehicle|lang):"),
        ],
        allow_reentry=True,
    )
