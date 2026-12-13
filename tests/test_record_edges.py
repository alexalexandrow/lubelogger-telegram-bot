"""Guided retries, direct submissions and final model validation."""

from pathlib import Path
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


@pytest.mark.parametrize(
    ("args", "key"),
    [
        ("bad", "usage_service"),
        ("0 Oil 1", "invalid_odometer"),
        ("1 Oil -1", "invalid_cost"),
        ('1 "   " 5', "invalid_description"),
    ],
)
async def test_service_input(app: Application, args: str, key: str) -> None:
    assert (await send(app, "/service " + args))["text"] == get_text(key, "en")


async def test_service_draft_retry(app: Application) -> None:
    from bot.handlers import service

    await rejected(app, service, "/service 123 Oil 5")
    await send(app, "/service")
    for value, field in [
        ("-1", "odometer"),
        ("123", None),
        (" ", "description"),
        ("Oil", None),
        ("NaN", "cost"),
    ]:
        result = await send(app, value)
        if field:
            assert get_text("invalid_" + field, "en") in result["text"]
    assert app.user_data[10]["service_description"] == "Oil"
    app.user_data[10]["service_odometer"] = "0"
    assert (await send(app, "20"))["text"] == get_text("invalid_odometer", "en")
    assert "service_description" not in app.user_data[10]
    update, ctx = dialog(app)
    ctx.user_data["service_description"] = "Oil"
    assert await service.service_cancel(update, ctx) == ConversationHandler.END
    assert not ctx.user_data
    update.message.reply_text.assert_awaited_once_with(get_text("conversation_cancelled", "en"))


def test_service_factory() -> None:
    from bot.handlers.service import get_service_conversation_handler, service_cancel

    handler = get_service_conversation_handler()
    assert handler.fallbacks[0].callback is service_cancel


async def test_mileage_retries(app: Application) -> None:
    from bot.handlers import odometer

    await rejected(app, odometer, "/odo 123")
    for args, key in [("bad", "usage_odo"), ("0", "invalid_odometer")]:
        assert (await send(app, "/odo " + args))["text"] == get_text(key, "en")
    await send(app, "/odo --vehicle 8")
    for value in ("bad", "0", "1.5", "inf"):
        assert get_text("invalid_odometer", "en") in (await send(app, value))["text"]
        assert app.user_data[10]["odo_vehicle_override"] == 8
    await send(app, "/cancel")
    assert "odo_vehicle_override" not in app.user_data[10]
    update, ctx = dialog(app)
    ctx.user_data["odo_vehicle_override"] = 8
    assert await odometer.cancel(update, ctx) == ConversationHandler.END
    assert not ctx.user_data
    update.message.reply_text.assert_awaited_once_with(get_text("conversation_cancelled", "en"))


@pytest.mark.parametrize("case", ["offline", "api", "empty"])
async def test_vehicle_failures(app: Application, case: str) -> None:
    from bot.exceptions import LubeLoggerUnreachableError

    client = app.bot_data["lubelogger_client"]
    store = app.bot_data["config_store"]
    client.get_vehicles.return_value = []
    client.get_vehicles.side_effect = {
        "api": LubeLoggerApiError(403, "private"),
        "offline": LubeLoggerUnreachableError("offline"),
        "empty": None,
    }[case]
    expected = {
        "api": "lubelogger_error",
        "offline": "lubelogger_unreachable",
        "empty": "no_vehicles",
    }[case]
    assert get_text(expected, "en") in (await send(app, "/vehicle"))["text"]
    answer = await send(app, "vehicle:8", button=True)
    if case == "offline":
        store.set_active_vehicle.assert_awaited_once_with(10, 8)
        assert "Vehicle #8" in answer["text"]
    else:
        store.set_active_vehicle.assert_not_awaited()
        assert (
            get_text("vehicle_not_found" if case == "empty" else "lubelogger_error", "en")
            in answer["text"]
        )


async def test_settings_boundaries(app: Application, tmp_path: Path) -> None:
    from bot.models.preferences import Preferences
    from tests.test_dispatch import settings_store

    store = await settings_store(app, tmp_path)
    assert get_text("pref_zone_invalid", "en") in (await send(app, "/settings tz"))["text"]
    for menu in ("units", "shortcuts", "tz"):
        assert "reply_markup" in await send(app, "menu:pref:" + menu, button=True)
    for name, value in [("UTC", "UTC"), ("Invalid", "UTC"), ("default", None)]:
        await send(app, "menu:pref:zone:" + name, button=True)
        assert (await store.preferences(10)).timezone == value
    await store.save_preferences(10, Preferences(favorite_vehicle=9))
    app.bot_data["lubelogger_client"].get_vehicles.side_effect = ValueError
    page = await send(app, "menu:pref:use:9", button=True)
    assert get_text("lubelogger_error", "en") in page["text"]
    assert await store.get_active_vehicle(10) == 5
    app.bot_data["vehicle_access"] = {10: [5]}
    page = await send(app, "menu:pref:use:9", button=True)
    assert get_text("card_changed", "en") in page["text"]
    page = await send(app, "menu:pref:export", button=True)
    assert '"favorite_vehicle":null' in page["text"]
    assert (await store.preferences(10)).favorite_vehicle == 9


async def test_stale_review_and_refusal(app: Application, tmp_path: Path) -> None:
    from tests.test_dispatch import confirm, settings_store

    store = await settings_store(app, tmp_path)
    write = app.bot_data["lubelogger_client"].add_odometer_record
    await send(app, "/odo 123")
    await confirm(app, "edit:odometer")
    await confirm(app)
    write.assert_not_awaited()
    await send(app, "/odo 125")
    await store.discard_draft(10)
    assert (await confirm(app))["text"] == get_text("review_expired", "en")
    write.assert_not_awaited()
    await send(app, "/odo 126")
    write.side_effect = LubeLoggerApiError(403, "private")
    assert (await confirm(app))["text"] == get_text("lubelogger_error", "en")
    write.assert_awaited_once()


@pytest.mark.parametrize("command", ["/report", "/reminders", "/history", "/export csv", "/resume"])
async def test_revoked_vehicle(app: Application, tmp_path: Path, command: str) -> None:
    from tests.test_dispatch import settings_store

    store = await settings_store(app, tmp_path)
    await store.put_draft(10, "x", '{"guided":{"fuel_vehicle_id":5}}')
    app.bot_data["vehicle_access"] = {10: [6]}
    assert get_text("no_vehicle", "en") in (await send(app, command))["text"]
    assert not app.bot_data["lubelogger_client"].mock_calls


async def test_staging_rechecks_permission(app: Application) -> None:
    from bot.handlers.review import stage
    from bot.models.validators import OdometerRecordModel

    update, ctx = dialog(app)
    ctx.bot_data["vehicle_access"] = {11: [5]}
    assert await stage(update.message, ctx, OdometerRecordModel(odometer=123), 10, 5, "en")
    update.message.reply_text.assert_awaited_once_with(get_text("no_vehicle", "en"))


async def test_group_choice_limits(app: Application) -> None:
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    from bot.middleware.group_guard import group_choice, group_command_allowed

    assert group_command_allowed("/odo 123", "log_bot", "commands")
    update, ctx = dialog(app)
    ctx.chat_data = {}
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Vehicle", callback_data="vehicle:5")]])
    for mid in range(33):
        update.message.reply_text.return_value.message_id = mid
        await group_choice(update, ctx, "Select", keyboard)
    choices = ctx.chat_data["group_choices"]
    assert list(choices) == list(range(1, 33))
    assert choices[32].owner == 10 and choices[32].options == {"group:vehicle:5"}
