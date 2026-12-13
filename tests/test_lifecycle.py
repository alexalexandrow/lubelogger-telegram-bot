"""Run application callbacks with real local storage and no network."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from telegram.error import InvalidToken

from bot import main
from bot.config import BotConfig, ConfigurationError


@pytest.fixture
def application(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    config = BotConfig(
        telegram_bot_token="123:test",
        lubelogger_url="http://example.invalid",
        allowed_user_ids=[10],
        db_path=str(tmp_path / "data.db"),
        _env_file=None,
    )
    monkeypatch.setattr(main, "load_config", lambda: config)
    monkeypatch.setattr(main, "set_record_timezone", MagicMock())
    monkeypatch.setattr(main.logging, "basicConfig", MagicMock())
    monkeypatch.setattr(main.logging.getLogger("httpx"), "setLevel", MagicMock())
    monkeypatch.setattr(main, "register_commands", AsyncMock())
    monkeypatch.setattr(main, "register_handlers", MagicMock())
    monkeypatch.setattr(main, "PollingBot", MagicMock())
    builder = MagicMock()
    app = builder.return_value.application_class.return_value.bot.return_value.build.return_value
    app.bot_data = {}
    monkeypatch.setattr(main.Application, "builder", builder)
    return app


async def test_boot(application: MagicMock) -> None:
    main.main()
    application.run_polling.assert_called_once_with()
    await application.post_shutdown(application)
    with patch.object(main, "LubeLoggerClient", return_value=AsyncMock()) as client:
        await application.post_init(application)
        main.register_commands.assert_awaited_once_with(application.bot)
        data = application.bot_data
        assert data["allowed_user_ids"] == [10]
        assert await data["subscriptions"].all() == []
        await data["config_store"].set_active_vehicle(10, 42)
        assert await data["config_store"].get_active_vehicle(10) == 42
        await application.post_shutdown(application)
        client.return_value.close.assert_awaited_once()


def test_startup_errors(application: MagicMock) -> None:
    application.run_polling.side_effect = InvalidToken()
    with pytest.raises(SystemExit) as exc:
        main.main()
    assert exc.value.code == 1
    with patch.object(main, "load_config", side_effect=ConfigurationError("bad setting")):
        with pytest.raises(SystemExit) as exc:
            main.main()
    assert exc.value.code == 1
    application.run_polling.assert_called_once()


@pytest.mark.parametrize("retention", [None, 0, 7])
async def test_jobs(application: MagicMock, retention: int | None) -> None:
    from types import SimpleNamespace

    config = main.load_config()
    config.sent_retention_days = retention or 0
    if retention is None:
        application.job_queue = None
    main.main()
    with patch.object(main, "LubeLoggerClient", return_value=AsyncMock()):
        await application.post_init(application)
    if retention is None:
        assert application.bot_data["default_zone"] == config.tz
        return
    jobs = {c.args[0].__name__: c for c in application.job_queue.run_repeating.call_args_list}
    assert jobs["notify"].kwargs == {"interval": 900, "first": 90}
    assert jobs["retry_queue_job"].kwargs["interval"] == config.queue_retry_interval
    assert ("cleanup" in jobs) == bool(retention)
    if retention:
        queue = AsyncMock()
        await jobs["cleanup"].args[0](SimpleNamespace(bot_data={"queue_service": queue}))
        queue.prune_sent.assert_awaited_once_with(retention)


async def test_telegram_failure_isolation() -> None:
    from types import SimpleNamespace

    from telegram.error import TelegramError

    bot = AsyncMock()
    bot.send_message.side_effect = [TelegramError("offline"), None]
    store = AsyncMock()
    store.get_language.return_value = "en"
    items = [SimpleNamespace(user_id=i) for i in (10, 11)]
    await main._notify_users(bot, store, items, "queue_synced", "queue_synced_multi")
    assert [c.kwargs["chat_id"] for c in bot.send_message.await_args_list] == [10, 11]
    await main.error_handler(None, SimpleNamespace(error=None))
    message = AsyncMock()
    message.reply_text.side_effect = TelegramError("offline")
    await main.error_handler(
        SimpleNamespace(effective_message=message), SimpleNamespace(error=ValueError("private"))
    )
    assert "private" not in message.reply_text.await_args.args[0]
