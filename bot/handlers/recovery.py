"""Reconstruct the next guided question or issue a fresh review after restart."""

import json

from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

from bot.handlers import fuel, odometer, service
from bot.handlers.access import permitted
from bot.handlers.personal import labels
from bot.handlers.review import issue
from bot.handlers.screens import mileage_prompt, prompt
from bot.i18n import get_text, get_text_with_units
from bot.models.draft import Draft

# Each completed field determines the next prompt. Never deserialize handlers.
_STEPS = {
    "fuel_vehicle_id": (fuel.DATE, "fuel_ask_date"),
    "fuel_date": (fuel.ODOMETER, "fuel_ask_odometer"),
    "fuel_odometer": (fuel.LITERS, "fuel_ask_liters"),
    "fuel_liters": (fuel.COST, "fuel_ask_cost"),
    "fuel_cost": (fuel.FULL_TANK, "fuel_ask_full_tank"),
    "fuel_is_fill_to_full": (fuel.MISSED_FUEL_UP, "fuel_ask_missed"),
    "service_vehicle_id": (service.ODOMETER, "service_prompt_odometer"),
    "service_odometer": (service.DESCRIPTION, "service_prompt_description"),
    "service_description": (service.COST, "service_prompt_cost"),
    "odo_vehicle_override": (odometer.ODOMETER, "prompt_odometer"),
}


async def resume(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user.id
    store = context.bot_data["config_store"]
    lang = await store.get_language(user)
    raw = await store.get_draft(user)
    for k in list(context.user_data):
        if k.startswith(("draft_", "fuel_", "service_", "odo_")) or k in ("review", "editing"):
            context.user_data.pop(k)
    if not raw:
        await update.message.reply_text(get_text("no_draft", lang))
        return ConversationHandler.END
    saved = json.loads(raw)
    if "guided" not in saved:
        draft = Draft.model_validate(saved)
        if draft.owner == user and draft.chat == update.effective_chat.id:
            await issue(
                update.message,
                context,
                Draft.create(user, user, draft.vehicle, draft.record()),
                lang,
            )
        return ConversationHandler.END
    fields = saved["guided"]
    keys = [key for key in _STEPS if key in fields]
    if not keys or keys[0] not in ("fuel_vehicle_id", "service_vehicle_id", "odo_vehicle_override"):
        await update.message.reply_text(get_text("no_draft", lang))
        return ConversationHandler.END
    if not permitted(context, user, fields[keys[0]]):
        await update.message.reply_text(get_text("no_vehicle", lang))
        return ConversationHandler.END
    context.user_data.update({k: fields[k] for k in keys})
    state, key = _STEPS[keys[-1]]
    text = get_text_with_units(labels(context), key, lang)
    if state in (fuel.ODOMETER, service.ODOMETER, odometer.ODOMETER):
        await mileage_prompt(update, context, lang, text)
        return state
    keyboard = None
    if state == fuel.DATE:
        keyboard = fuel._fuel_date_keyboard(lang)
    if state == fuel.FULL_TANK:
        keyboard = fuel._fuel_boolean_keyboard(
            lang, fuel.FUEL_FULL_TANK_YES_CALLBACK, fuel.FUEL_FULL_TANK_NO_CALLBACK
        )
    if state == fuel.MISSED_FUEL_UP:
        keyboard = fuel._fuel_boolean_keyboard(
            lang, fuel.FUEL_MISSED_YES_CALLBACK, fuel.FUEL_MISSED_NO_CALLBACK
        )
    await prompt(update, context, lang, text, keyboard)
    return state
