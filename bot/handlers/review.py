"""Private record preview and review actions."""

import asyncio
from decimal import Decimal

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Message, Update
from telegram.constants import ChatType
from telegram.ext import ContextTypes

from bot.exceptions import LubeLoggerApiError
from bot.handlers.access import permitted
from bot.handlers.personal import labels, personal
from bot.i18n import get_text, get_text_with_units
from bot.models.draft import Draft, Record
from bot.models.validators import GasRecordModel
from bot.regional import display_date, money, number
from bot.services.assistance import duplicate_warning, last_mileage
from bot.services.queue_service import submit_record
from bot.units import DisplayUnits, get_display_units


def preview(draft: Draft, lang: str, units: DisplayUnits) -> str:
    title = get_text(
        "review_title", lang, kind=get_text("add_" + draft.kind, lang), vehicle=draft.vehicle
    )
    lines = [title, ""]
    record = draft.record()
    for field, value in record.model_dump().items():
        if isinstance(value, bool):
            value = get_text("fuel_yes_button" if value else "fuel_no_button", lang)
        elif field == "date":
            value = display_date(value, lang)
        elif field == "odometer":
            value = f"{number(value, lang)} {units.distance}"
        elif field == "liters":
            value = f"{number(value, lang)} {units.volume}"
        elif field == "cost":
            value = money(value, units.currency, lang)
        lines.append(f"{get_text('field_' + field, lang)} · {value}")
    if isinstance(record, GasRecordModel):
        price = Decimal(str(record.cost)) / Decimal(str(record.liters))
        shown = format(price, ".3f")
        lines.append(
            f"{get_text('unit_price', lang)} · {money(shown, units.currency, lang)}/{units.volume}"
        )
    return "\n".join(lines)


def controls(draft: Draft, lang: str) -> InlineKeyboardMarkup:
    edits = [
        InlineKeyboardButton(
            "✎ " + get_text("field_" + key, lang), callback_data=f"review:{draft.token}:edit:{key}"
        )
        for key in draft.fields
    ]
    return InlineKeyboardMarkup(
        [
            *[edits[i : i + 2] for i in range(0, len(edits), 2)],
            [
                InlineKeyboardButton(
                    get_text(label, lang), callback_data=f"review:{draft.token}:{action}"
                )
                for label, action in (("review_save", "save"), ("menu_cancel", "cancel"))
            ],
        ]
    )


async def issue(
    message: Message,
    context: ContextTypes.DEFAULT_TYPE,
    draft: Draft,
    lang: str,
    *,
    allow_direct: bool = False,
) -> bool:
    if not permitted(context, draft.owner, draft.vehicle):
        await message.reply_text(get_text("no_vehicle", lang))
        return True
    text = preview(draft, lang, get_display_units(labels(context)))
    client = context.bot_data["lubelogger_client"]
    latest, warning = await asyncio.gather(
        last_mileage(client, draft.vehicle),
        duplicate_warning(client, context.bot_data["queue_service"], draft),
    )
    if warning:
        text += "\n\n" + get_text(warning, lang)
    if latest is None:
        text += "\n\n" + get_text("history_unknown", lang)
    elif latest > draft.record().odometer:
        text += "\n\n" + get_text_with_units(labels(context), "lower_mileage", lang, reading=latest)
    if len(text.encode("utf-16-le")) > 8192:
        await message.reply_text(get_text("review_long", lang))
        return True
    if allow_direct and not warning and latest is not None and latest <= draft.record().odometer:
        await context.bot_data["config_store"].discard_draft(draft.owner)
        return False
    await context.bot_data["config_store"].put_draft(
        draft.owner, draft.token, draft.model_dump_json()
    )
    sent = await message.reply_text(text, reply_markup=controls(draft, lang))
    context.user_data["review"] = (draft, sent.message_id)
    return True


async def stage(
    message: Message,
    context: ContextTypes.DEFAULT_TYPE,
    record: Record,
    user: int,
    vehicle: int,
    lang: str,
) -> bool:
    if not permitted(context, user, vehicle):
        await message.reply_text(get_text("no_vehicle", lang))
        return True
    if message.chat.type != ChatType.PRIVATE:
        return False
    draft = Draft.create(user, message.chat.id, vehicle, record)
    return await issue(message, context, draft, lang, allow_direct=not personal(context).confirm)


async def invalidate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_chat.type != ChatType.PRIVATE:
        return
    query = update.callback_query
    if not query or not (query.data or "").startswith("menu:pref:apply:"):
        context.user_data.pop("restore", None)
    if (
        update.message
        and (update.message.text or "").lower().split("@")[0].split(" ")[0] == "/resume"
    ):
        return
    if (update.message and (update.message.text or "").startswith("/")) or (
        query and (query.data or "").startswith(("menu:", "lang:", "vehicle:", "add:"))
    ):
        await context.bot_data["config_store"].discard_draft(update.effective_user.id)
        context.user_data.pop("review", None)
        context.user_data.pop("editing", None)


async def review_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user.id
    lang = await context.bot_data["config_store"].get_language(user)
    _, token, action = query.data.split(":", 2)
    current = context.user_data.get("review")
    if (
        not current
        or not permitted(context, user, current[0].vehicle)
        or not current[0].matches(user, update.effective_chat.id, token)
        or current[1] != query.message.message_id
    ):
        await query.answer(get_text("review_expired", lang))
        return
    draft, _ = current
    await query.answer()
    if action.startswith("edit:"):
        key = action[5:]
        if key not in draft.fields:
            return
        if isinstance(draft.fields[key], bool):
            await replace_field(query.message, context, draft, key, not draft.fields[key], lang)
        else:
            context.user_data["editing"] = key
            await query.edit_message_text(
                get_text("review_edit", lang, field=get_text("field_" + key, lang))
            )
        return
    if context.user_data.get("editing"):
        return
    context.user_data.pop("review")
    if not await context.bot_data["config_store"].discard_draft(user, draft.token):
        await query.edit_message_text(get_text("review_expired", lang))
        return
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
            get_text_with_units(labels(context), kind + "_saved", lang, **draft.fields)
            if saved
            else get_text(kind + "_queued", lang)
        )
        if saved:
            text += "\n" + get_text(
                "saved_correction", lang, vehicle=draft.vehicle, date=draft.record().date
            )
    await query.edit_message_text(text)


async def replace_field(
    message: Message,
    context: ContextTypes.DEFAULT_TYPE,
    draft: Draft,
    key: str,
    value: str | bool,
    lang: str,
) -> None:
    fields = {**draft.fields, key: value}
    try:
        model = type(draft.record())
        updated = Draft.create(draft.owner, draft.chat, draft.vehicle, model.model_validate(fields))
    except ValueError:
        await message.reply_text(get_text("review_invalid", lang))
        return
    await issue(message, context, updated, lang)
    if context.user_data["review"][0].token == updated.token:
        context.user_data.pop("editing", None)


async def edit_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    key = context.user_data.get("editing")
    if not key or update.effective_chat.type != ChatType.PRIVATE:
        return
    draft, _ = context.user_data["review"]
    lang = await context.bot_data["config_store"].get_language(draft.owner)
    value = update.message.text.strip()
    if key in ("cost", "liters"):
        value = value.replace(",", ".")
    await replace_field(update.message, context, draft, key, value, lang)
