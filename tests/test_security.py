"""Regression tests for the CLI's logs and API errors."""

import logging
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from telegram.error import InvalidToken

from bot.config import BotConfig
from bot.exceptions import LubeLoggerApiError
from bot.main import main
from bot.services.lubelogger_client import LubeLoggerClient


def test_startup_logs_hide_tokens(capsys: pytest.CaptureFixture[str]) -> None:
    token = "123456:example-token"
    config = BotConfig(
        telegram_bot_token=token,
        lubelogger_url="http://localhost",
        allowed_user_ids=[1],
        _env_file=None,
    )

    def reject_token() -> None:
        logging.getLogger("httpx").info("POST https://api.telegram.org/bot%s/getMe", token)
        try:
            raise InvalidToken(f"The token {token} was rejected")
        except InvalidToken:
            logging.getLogger("telegram").exception("Initialization failed")
            raise

    root = logging.getLogger()
    http_logger = logging.getLogger("httpx")
    handlers, level, http_level = root.handlers[:], root.level, http_logger.level
    for handler in handlers:
        root.removeHandler(handler)
    try:
        with (
            patch("bot.main.load_config", return_value=config),
            patch("bot.main.set_record_timezone"),
            patch("bot.main.Application") as application,
            pytest.raises(SystemExit, match="1"),
        ):
            builder = application.builder.return_value.application_class.return_value
            app = builder.bot.return_value.build.return_value
            app.run_polling.side_effect = reject_token
            main()
    finally:
        for handler in root.handlers[:]:
            root.removeHandler(handler)
            handler.close()
        for handler in handlers:
            root.addHandler(handler)
        root.setLevel(level)
        http_logger.setLevel(http_level)

    output = capsys.readouterr().err
    assert "Initialization failed" in output
    assert token not in output
    assert "api.telegram.org" not in output


def test_model_errors_hide_input_values() -> None:
    with pytest.raises(ValueError) as error:
        BotConfig(
            telegram_bot_token="sensitive",
            lubelogger_url="http://localhost",
            lubelogger_password="private",
            allowed_user_ids=[1],
            _env_file=None,
        )
    assert "LUBELOGGER_USERNAME" in str(error.value)
    assert "input_value" not in str(error.value)


async def test_api_error_omits_response_body(caplog: pytest.LogCaptureFixture) -> None:
    client = LubeLoggerClient("http://localhost", "")
    response = httpx.Response(403, text="Authorization: Basic private-value")
    try:
        with (
            patch.object(client._client, "request", AsyncMock(return_value=response)),
            pytest.raises(LubeLoggerApiError) as error,
        ):
            await client.get_vehicles()
        assert "private-value" not in str(error.value)
        assert "private-value" not in caplog.text
        assert "403" in caplog.text
    finally:
        await client.close()
