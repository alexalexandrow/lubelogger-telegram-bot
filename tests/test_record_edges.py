"""Guided retries, direct submissions and final model validation."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from telegram.ext import Application, ConversationHandler

from bot.exceptions import LubeLoggerApiError
from bot.handlers import fuel
from bot.i18n import get_text
from tests.test_dispatch import app, send

__all__ = ["app"]


async def test_fuel_retries(app: Application) -> None:
    assert (await send(app, "/fuel bad"))["text"] == get_text("usage_fuel", "en")
    await send(app, "/fuel")
    await send(app, "fuel_date_today", button=True)
    for value, field in [
        ("bad", "odometer"),
        ("1.1", "odometer"),
        ("25", None),
        ("0", "liters"),
        ("12", None),
        ("-1", "cost"),
        ("10", None),
    ]:
        response = await send(app, value)
        if field:
            assert get_text("invalid_" + field, "en") in response["text"]
    for valid in ("yes", "no"):
        retry = await send(app, "maybe")
        assert "reply_markup" in retry
        await send(app, valid)
    assert "fuel_liters" not in app.user_data[10]
    app.bot_data["lubelogger_client"].add_gas_record.assert_not_awaited()


async def rejected(app: Application, handler: object, command: str) -> None:
    with (
        patch.object(handler, "stage", return_value=False),
        patch.object(
            handler, "submit_record", side_effect=LubeLoggerApiError(400, "private")
        ) as submit,
    ):
        result = await send(app, command)
        submit.assert_awaited_once()
        assert result["text"] == get_text("lubelogger_error", "en")


async def test_fuel_rejection(app: Application) -> None:
    await rejected(app, fuel, "/fuel 30 3 12")


def dialog(app: Application) -> tuple[SimpleNamespace, SimpleNamespace]:
    return SimpleNamespace(
        effective_user=SimpleNamespace(id=10), message=AsyncMock(), callback_query=AsyncMock()
    ), SimpleNamespace(bot_data=app.bot_data, user_data={})


@pytest.mark.parametrize(("field", "bad"), [("odometer", 0), ("liters", 0), ("cost", -1)])
async def test_invalid_fuel_draft(app: Application, field: str, bad: int) -> None:
    update, ctx = dialog(app)
    ctx.user_data.update(
        fuel_odometer=10,
        fuel_liters=5,
        fuel_cost=1,
        fuel_date="2020-01-01",
        fuel_is_fill_to_full=True,
    )
    ctx.user_data["fuel_" + field] = bad
    assert (
        await fuel._finish_fuel_record(ctx, 10, "en", False, update.message)
        == ConversationHandler.END
    )
    update.message.reply_text.assert_awaited_once_with(get_text("invalid_" + field, "en"))
    assert not ctx.user_data


async def test_fuel_cancel_or_missing_message(app: Application) -> None:
    update, ctx = dialog(app)
    update.callback_query.message = None
    for handler in (fuel.cancel_command, fuel.fuel_missed_fuel_up_callback):
        ctx.user_data["fuel_cost"] = 30
        assert await handler(update, ctx) == ConversationHandler.END
        assert not ctx.user_data
    update.callback_query.answer.assert_awaited_once()
    update.message.reply_text.assert_awaited_once_with(get_text("conversation_cancelled", "en"))
