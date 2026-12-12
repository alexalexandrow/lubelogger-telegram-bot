from unittest.mock import AsyncMock, MagicMock

import pytest
from telegram.error import TelegramError

from bot.command_catalog import COMMAND_CATALOG, register_commands
from bot.handlers.menu import menu_callback
from bot.handlers.settings import start_command
from bot.i18n import get_text


@pytest.mark.asyncio
async def test_register_commands_continues_after_failure(caplog: pytest.LogCaptureFixture) -> None:
    bot = AsyncMock()
    bot.set_my_commands.side_effect = [TelegramError("secret"), True]
    await register_commands(bot)
    default, it = bot.set_my_commands.await_args_list
    assert "secret" not in caplog.text
    for call, lang in [(default, None), (it, "it")]:
        assert call.kwargs["language_code"] == lang
        assert [(c.command, c.description) for c in call.args[0]] == [
            (c.name, get_text(c.description_key, lang or "en"))
            for c in COMMAND_CATALOG
            if c.show_in_help
        ]


async def test_private_menu_edits_in_place() -> None:
    update, context = MagicMock(), MagicMock()
    update.effective_chat.type = "private"
    update.effective_user.id = 42
    update.message.reply_text = AsyncMock()
    store = AsyncMock()
    store.get_language.return_value = "it"
    context.bot_data = {"config_store": store, "allowed_user_ids": [42]}
    await start_command(update, context)
    keyboard = update.message.reply_text.await_args.kwargs["reply_markup"]
    assert keyboard.inline_keyboard[0][0].text == "Scegli veicolo"
    update.message = None
    query = update.callback_query = AsyncMock()
    query.data = "menu:help"
    await menu_callback(update, context)
    assert "/fuel" in query.edit_message_text.await_args.args[0]
    update.effective_chat.type = "group"
    await menu_callback(update, context)
    query.edit_message_text.assert_awaited_once()
