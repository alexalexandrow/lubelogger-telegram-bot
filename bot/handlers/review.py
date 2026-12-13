"""Private record preview and review actions."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Message, Update
from telegram.constants import ChatType
from telegram.ext import ContextTypes

from bot.exceptions import LubeLoggerApiError
from bot.i18n import get_text, get_text_with_units
from bot.models.draft import Draft, Record
from bot.services.queue_service import submit_record
from bot.units import DisplayUnits, get_display_units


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


def controls(draft: Draft, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    get_text(label, lang), callback_data=f"review:{draft.token}:{action}"
                )
                for label, action in (("review_save", "save"), ("menu_cancel", "cancel"))
            ]
        ]
    )


async def issue(
    message: Message, context: ContextTypes.DEFAULT_TYPE, draft: Draft, lang: str
) -> None:
    text = preview(draft, lang, get_display_units(context.bot_data))
    sent = await message.reply_text(text, reply_markup=controls(draft, lang))
    context.user_data["review"] = (draft, sent.message_id)


async def stage(
    message: Message,
    context: ContextTypes.DEFAULT_TYPE,
    record: Record,
    user: int,
    vehicle: int,
    lang: str,
) -> bool:
    if message.chat.type != ChatType.PRIVATE:
        return False
    draft = Draft.create(user, message.chat.id, vehicle, record)
    await issue(message, context, draft, lang)
    return True


async def invalidate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_chat.type != ChatType.PRIVATE:
        return
    query = update.callback_query
    if (update.message and (update.message.text or "").startswith("/")) or (
        query and (query.data or "").startswith(("menu:", "lang:", "vehicle:", "add:"))
    ):
        context.user_data.pop("review", None)


async def review_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user.id
    lang = await context.bot_data["config_store"].get_language(user)
    _, token, action = query.data.split(":", 2)
    current = context.user_data.get("review")
    if (
        not current
        or not current[0].matches(user, update.effective_chat.id, token)
        or current[1] != query.message.message_id
    ):
        await query.answer(get_text("review_expired", lang))
        return
    draft, _ = context.user_data.pop("review")
    await query.answer()
    if action != "save":
        await query.edit_message_text(get_text("conversation_cancelled", lang))
        return
    kind = "odometer" if draft.kind == "odo" else draft.kind
    try:
        saved = await submit_record(
            context.bot_data["lubelogger_client"],
            context.bot_data["queue_service"],
            user,
            draft.vehicle,
            draft.payload(),
        )
    except LubeLoggerApiError:
        text = get_text("lubelogger_error", lang)
    else:
        text = (
            get_text_with_units(context.bot_data, kind + "_saved", lang, **draft.fields)
            if saved
            else get_text(kind + "_queued", lang)
        )
    await query.edit_message_text(text)
