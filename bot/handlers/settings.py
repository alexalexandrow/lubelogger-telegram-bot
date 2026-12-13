"""Settings handlers — language selection and welcome message."""

from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes, filters

from bot.handlers.access import active_vehicle
from bot.handlers.screens import home_screen, selector, show
from bot.i18n import get_text
from bot.languages import SUPPORTED_LANGUAGES as SUPPORTED_LANGUAGES
from bot.services.config_store import ConfigStore


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start — welcome message plus vehicle prompt if needed."""
    config_store: ConfigStore = context.bot_data["config_store"]
    user_id = update.effective_user.id
    lang = await config_store.get_language(user_id)
    vehicle = await active_vehicle(context, user_id)

    text = get_text("start_no_vehicle" if vehicle is None else "welcome", lang)
    await home_screen(update, context, lang, text, vehicle)


async def lang_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /lang and show language selection keyboard."""
    lang = await context.bot_data["config_store"].get_language(update.effective_user.id)
    keyboard = [
        [InlineKeyboardButton(name, callback_data=f"lang:{code}")]
        for code, name in SUPPORTED_LANGUAGES.items()
    ]
    await selector(
        update,
        context,
        "Select language / Seleziona lingua:",
        lang,
        keyboard=InlineKeyboardMarkup(keyboard),
    )


async def lang_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle language selection callback from inline keyboard."""
    query = update.callback_query
    user_id = update.effective_user.id
    allowed_ids = context.bot_data.get("allowed_user_ids")
    if not allowed_ids or user_id not in allowed_ids:
        await query.answer()
        return

    await query.answer()
    callback_data = (query.data or "").removeprefix("group:")
    lang_code = callback_data.split(":", 1)[1] if ":" in callback_data else ""
    if lang_code not in SUPPORTED_LANGUAGES:
        await show(update, get_text("invalid_language", "en"), "en", back="lang", edit=True)
        return

    config_store: ConfigStore = context.bot_data["config_store"]
    await config_store.set_language(user_id, lang_code)
    await show(
        update,
        get_text("lang_changed", lang_code, language=SUPPORTED_LANGUAGES[lang_code]),
        lang_code,
        back="lang",
        edit=True,
    )


def get_settings_handlers(
    auth_filter: filters.BaseFilter | None = None,
) -> tuple[CommandHandler, CommandHandler, CallbackQueryHandler]:
    """Return the command and callback handlers for settings."""
    return (
        CommandHandler("start", start_command, filters=auth_filter),
        CommandHandler("lang", lang_command, filters=auth_filter),
        CallbackQueryHandler(
            lang_callback, pattern=rf"^(?:group:)?lang:(?:{'|'.join(SUPPORTED_LANGUAGES)})$"
        ),
    )
