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

from bot.handlers.access import active_vehicle
from bot.handlers.fuel import begin_fuel, fuel_command, fuel_states
from bot.handlers.odometer import begin_odo, odo_command, odometer_states
from bot.handlers.recovery import resume
from bot.handlers.screens import home_screen, show
from bot.handlers.service import begin_service, service_command, service_states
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
    vehicle = await active_vehicle(context, update.effective_user.id)
    await home_screen(update, context, lang, get_text("conversation_cancelled", lang), vehicle)


async def guard_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query.message or query.message.message_id != context.user_data.get("draft_prompt"):
        await query.answer()
        raise ApplicationHandlerStop


async def quick_entry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int | None:
    query = update.callback_query
    await query.answer()
    user = update.effective_user.id
    if update.effective_chat.type != ChatType.PRIVATE or user not in context.bot_data.get(
        "allowed_user_ids", ()
    ):
        return None
    _, action, vehicle = query.data.split(":")
    store = context.bot_data["config_store"]
    lang = await store.get_language(user)
    active = await active_vehicle(context, user)
    if active != int(vehicle):
        await show(update, get_text("card_changed", lang), lang, back="card")
        return None
    clear_draft(context)
    context.user_data["draft_back"] = "card"
    begin = {"fuel": begin_fuel, "service": begin_service, "odo": begin_odo}
    return await begin[action](update, context, lang, active)


def records(auth: filters.BaseFilter) -> ConversationHandler:
    fuel = fuel_states()
    service = service_states()
    odo = odometer_states()
    # States are keyed by user and chat. Navigation continues in group 0.
    return ConversationHandler(
        entry_points=[
            CommandHandler("resume", resume, filters=auth & filters.ChatType.PRIVATE),
            CommandHandler(list(WRITES), start_record, filters=auth),
            CallbackQueryHandler(quick_entry, pattern=r"^add:(fuel|service|odo):[1-9][0-9]*$"),
        ],
        states={**fuel, **service, **odo},
        fallbacks=[
            CommandHandler(
                [
                    "history",
                    "report",
                    "export",
                    "reminders",
                    "settings",
                    "cancel",
                    "start",
                    "lang",
                    "vehicle",
                    "help",
                    "license",
                    "source",
                    "last",
                    "queue",
                    "status",
                ],
                end_record,
                filters=auth,
            ),
            CallbackQueryHandler(end_record, pattern=r"^(menu|vehicle|lang):"),
        ],
        allow_reentry=True,
    )
