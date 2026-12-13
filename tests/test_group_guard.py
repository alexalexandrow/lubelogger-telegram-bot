"""Access checks apply before Telegram dispatch, including inline buttons."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError
from telegram.ext import ApplicationHandlerStop

from bot.config import BotConfig
from bot.middleware.group_guard import GroupGuard


@pytest.fixture
def config(monkeypatch: pytest.MonkeyPatch) -> BotConfig:
    monkeypatch.setenv("ALLOWED_CHAT_IDS", "-1001, -1002")
    monkeypatch.setenv("GROUP_MODE", "mention_only")
    return BotConfig(
        telegram_bot_token="123:test",
        lubelogger_url="http://test",
        allowed_user_ids=[10],
        _env_file=None,
    )


@pytest.mark.parametrize(
    ("text", "allowed"),
    [
        ("/status@Log_Bot", True),
        ("/status@OTHER", False),
        ("/status", False),
        ("ordinary messages", False),
        ("/odo@log_bot", False),
        ("/fuel@log_bot --vehicle 5", False),
        ("/service@log_bot   ", False),
        ("/odo@log_bot 120", True),
        ("/service@log_bot 120 oil 50", True),
        ("/fuel@LOG_BOT 120 25 43", True),
    ],
)
async def test_group_messages(config: BotConfig, text: str, allowed: bool) -> None:
    guard = GroupGuard(config)
    update = MagicMock(callback_query=None)
    update.effective_user.id = 10
    update.effective_chat = SimpleNamespace(type="supergroup", id=-1001)
    update.message.text = text
    context = MagicMock()
    context.bot.username = "log_bot"
    if allowed:
        await guard(update, context)
    else:
        with pytest.raises(ApplicationHandlerStop):
            await guard(update, context)


async def test_group_callback_and_private_access(config: BotConfig) -> None:
    update = MagicMock()
    update.effective_user.id = 10
    update.effective_chat = SimpleNamespace(type="group", id=-1002)
    guard = GroupGuard(config)
    update.callback_query.answer = AsyncMock()
    with pytest.raises(ApplicationHandlerStop):
        await guard(update, MagicMock())
    update.effective_chat.id = -1003
    with pytest.raises(ApplicationHandlerStop):
        await guard(update, MagicMock())
    update.effective_chat.id = -1001
    update.effective_user.id = 11
    with pytest.raises(ApplicationHandlerStop):
        await guard(update, MagicMock())
    update.effective_user.id = 10
    config.group_mode = "disabled"
    with pytest.raises(ApplicationHandlerStop):
        await GroupGuard(config)(update, MagicMock())
    update.effective_chat = SimpleNamespace(type="private", id=10)
    update.callback_query = None
    await GroupGuard(config)(update, MagicMock())


@pytest.mark.parametrize(
    "env",
    [
        {"TZ": "Invalid/Zone"},
        {"ALLOWED_CHAT_IDS": "123"},
        {"GROUP_MODE": "unknown"},
        {"SENT_RETENTION_DAYS": "-1"},
    ],
)
def test_bad_settings(monkeypatch: pytest.MonkeyPatch, env: dict[str, str]) -> None:
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(ValidationError):
        BotConfig(
            telegram_bot_token="tok",
            lubelogger_url="http://test",
            allowed_user_ids=[10],
            _env_file=None,
        )
