"""Private personal settings. Group and vehicle permissions stay server-side."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from bot.handlers.screens import show
from bot.i18n import get_text
from bot.models.preferences import Preferences
from bot.units import get_display_units


def button(label: str, action: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(label, callback_data="menu:pref:" + action)


async def settings_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE, notice: str = ""
) -> None:
    store = context.bot_data["config_store"]
    user = update.effective_user.id
    lang = await store.get_language(user)
    prefs = await store.preferences(user)
    units = prefs.labels(get_display_units(context.bot_data))
    lines = [
        get_text("menu_settings", lang),
        f"{get_text('pref_lang', lang)} · {lang.upper()}",
        f"{get_text('pref_units', lang)} · {units.distance} / {units.volume} / {units.currency}",
    ]
    if notice:
        lines.append(notice)
    rows = [[InlineKeyboardButton(get_text("menu_lang", lang), callback_data="menu:lang")]]
    rows.append([button(get_text("pref_reset", lang), "reset")])
    await show(update, "\n".join(lines), lang, InlineKeyboardMarkup(rows))


async def preference_action(
    update: Update, context: ContextTypes.DEFAULT_TYPE, action: str
) -> None:
    store = context.bot_data["config_store"]
    user = update.effective_user.id
    lang = await store.get_language(user)
    if action == "reset":
        keyboard = InlineKeyboardMarkup([[button(get_text("pref_reset", lang), "reset_yes")]])
        await show(update, get_text("pref_sure", lang), lang, keyboard, back="settings")
        return
    if action == "reset_yes":
        await store.save_preferences(user, Preferences())
        await settings_command(update, context, get_text("pref_reset_done", lang))
