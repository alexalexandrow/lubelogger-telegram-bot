from unittest.mock import AsyncMock, MagicMock

import pytest
from telegram.error import TelegramError

from bot.command_catalog import COMMAND_CATALOG, register_commands
from bot.handlers.menu import menu_callback
from bot.handlers.settings import start_command
from bot.i18n import get_text
from bot.languages import SUPPORTED_LANGUAGES


@pytest.mark.asyncio
async def test_register_commands_continues_after_failure(caplog: pytest.LogCaptureFixture) -> None:
    bot = AsyncMock()
    bot.set_my_commands.side_effect = [TelegramError("secret")] + [True] * (
        len(SUPPORTED_LANGUAGES) - 1
    )
    await register_commands(bot)
    calls = bot.set_my_commands.await_args_list
    assert "secret" not in caplog.text
    for call, code in zip(calls, SUPPORTED_LANGUAGES, strict=True):
        lang = None if code == "en" else code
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


async def test_navigation_clears_only_draft_fields() -> None:
    from telegram.ext import ConversationHandler

    from bot.handlers.records import end_record

    context = MagicMock()
    context.user_data = dict(
        fuel_date="today", service_vehicle_id=5, odo_vehicle_override=4, draft_prompt=8, other=True
    )
    assert await end_record(MagicMock(), context) == ConversationHandler.END
    assert context.user_data == {"other": True}


async def test_stale_fuel_keyboard_is_ignored() -> None:
    from telegram.ext import ApplicationHandlerStop

    from bot.handlers.records import guard_prompt

    update, context = MagicMock(), MagicMock()
    update.callback_query.answer = AsyncMock()
    update.callback_query.message.message_id = 12
    context.user_data = {"draft_prompt": 13}
    with pytest.raises(ApplicationHandlerStop):
        await guard_prompt(update, context)
    update.callback_query.answer.assert_awaited_once()
