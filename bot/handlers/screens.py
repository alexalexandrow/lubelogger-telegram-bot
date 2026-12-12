"""Private Telegram screens shared by commands and inline buttons."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatType, ParseMode

from bot.i18n import get_text


def menu_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(get_text("menu_" + item, lang), callback_data="menu:" + item)
                for item in row
            ]
            for row in (("vehicle",), ("fuel", "odo"), ("status", "queue"), ("lang", "help"))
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
                    [InlineKeyboardButton(get_text("menu_home", lang), callback_data="menu:home")],
                ]
            )
    if reply_markup:
        options["reply_markup"] = reply_markup
    if update.message is None:
        await update.callback_query.edit_message_text(text, **options)
    else:
        await update.message.reply_text(text, **options)
