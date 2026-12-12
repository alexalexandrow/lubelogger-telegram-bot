from unittest.mock import AsyncMock

import pytest
from telegram.error import TelegramError

from bot.command_catalog import COMMAND_CATALOG, register_commands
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
