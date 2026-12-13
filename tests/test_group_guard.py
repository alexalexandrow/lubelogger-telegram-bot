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


@pytest.mark.parametrize(
    ("chat", "user", "text", "allowed"),
    [
        (-1001, 10, "/status@log_bot", True),
        (-1001, 11, "/status@log_bot", False),
        (-1001, 10, "/fuel@log_bot 1 1 1", False),
        (-1001, 10, "/odo 123", False),
        (-1002, 11, "/odo@log_bot 123", True),
        (-1003, 10, "/status@log_bot", False),
        (-1004, 10, "/status@log_bot", False),
        (-1002, 12, "/status@log_bot", False),
    ],
)
async def test_family_policy(
    monkeypatch: pytest.MonkeyPatch, chat: int, user: int, text: str, allowed: bool
) -> None:
    monkeypatch.setenv(
        "FAMILY_GROUPS",
        '{"-1001":{"members":[10]},'
        '"-1002":{"members":[11,12],"read_only":false},"-1003":{"members":[10]}}',
    )
    config = BotConfig(
        telegram_bot_token="123:test",
        lubelogger_url="http://test",
        allowed_user_ids=[10, 11],
        allowed_chat_ids=[-1001, -1002, -1004],
        group_mode="commands",
        _env_file=None,
    )
    update = MagicMock(callback_query=None)
    update.effective_user.id = user
    update.effective_chat = SimpleNamespace(type="group", id=chat)
    update.message.text = text
    context = MagicMock()
    context.bot.username = "log_bot"
    if allowed:
        await GroupGuard(config)(update, context)
    else:
        with pytest.raises(ApplicationHandlerStop):
            await GroupGuard(config)(update, context)
