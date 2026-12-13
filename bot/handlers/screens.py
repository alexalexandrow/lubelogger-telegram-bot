"""Private Telegram screens shared by commands and inline buttons."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatType, ParseMode
from telegram.ext import ContextTypes

from bot.i18n import get_text
from bot.middleware.group_guard import group_choice


def menu_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(get_text("menu_" + item, lang), callback_data="menu:" + item)
                for item in row
            ]
            for row in (("vehicle", "card"), ("fuel", "odo"), ("status", "queue"), ("lang", "help"))
        ]
    )


async def show(
    update: Update,
    text: str,
    lang: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    *,
    html: bool = False,
    home: bool = False,
    back: str | None = None,
    edit: bool = False,
) -> None:
    """Edit a button screen in place or send a response to a slash command."""
    options = {}
    if html:
        options["parse_mode"] = ParseMode.HTML
    if update.effective_chat.type == ChatType.PRIVATE:
        if home:
            reply_markup = menu_keyboard(lang)
        else:
            rows = list(reply_markup.inline_keyboard) if reply_markup else []
            reply_markup = InlineKeyboardMarkup(
                [
                    *rows,
                    navigation(lang, back=back),
                ]
            )
    if reply_markup:
        options["reply_markup"] = reply_markup
    if edit or update.message is None:
        await update.callback_query.edit_message_text(text, **options)
    else:
        await update.message.reply_text(text, **options)


def navigation(
    lang: str, *, back: str | None = None, draft: bool = False
) -> list[InlineKeyboardButton]:
    buttons = []
    if back:
        buttons.append(
            InlineKeyboardButton(get_text("menu_back", lang), callback_data="menu:" + back)
        )
    if draft:
        buttons.append(
            InlineKeyboardButton(get_text("menu_cancel", lang), callback_data="menu:cancel")
        )
    buttons.append(InlineKeyboardButton(get_text("menu_home", lang), callback_data="menu:home"))
    return buttons


async def prompt(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    lang: str,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    *,
    edit: bool = False,
) -> None:
    """Remember the latest prompt so earlier keyboards cannot answer a new draft."""
    kwargs = {}
    private = update.effective_chat.type == ChatType.PRIVATE
    if private:
        rows = list(reply_markup.inline_keyboard) if reply_markup else []
        reply_markup = InlineKeyboardMarkup(
            [*rows, navigation(lang, draft=True, back=context.user_data.get("draft_back"))]
        )
    if reply_markup:
        kwargs["reply_markup"] = reply_markup
    if edit or update.message is None:
        await update.callback_query.edit_message_text(text, **kwargs)
        message = update.callback_query.message
    else:
        message = await update.message.reply_text(text, **kwargs)
    if private:
        context.user_data["draft_prompt"] = message.message_id


def clear_prompt(context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("draft_prompt", None)
    context.user_data.pop("draft_back", None)


async def selector(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
    lang: str,
    keyboard: InlineKeyboardMarkup,
) -> None:
    if update.effective_chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
        await group_choice(update, context, text, keyboard)
    else:
        await show(update, text, lang, keyboard)
