"""Exercise Telegram routing with real updates and a local Bot API transport."""

import json
from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock

import pytest
from telegram import Update
from telegram.ext import Application, CallbackContext
from telegram.request import BaseRequest, RequestData

from bot.config import BotConfig
from bot.main import register_handlers

BOT = {"id": 100, "is_bot": True, "first_name": "Log", "username": "log_bot"}
USER = {"id": 10, "is_bot": False, "first_name": "Test"}


class TelegramStub(BaseRequest):
    read_timeout = 5

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self.errors: list[Exception] = []

    async def initialize(self) -> None:
        pass

    async def shutdown(self) -> None:
        pass

    async def do_request(
        self, url: str, method: str, request_data: RequestData | None = None, **kwargs: object
    ) -> tuple[int, bytes]:
        params = request_data.parameters if request_data else {}
        endpoint = url.rsplit("/", 1)[1]
        result: Any = True
        if endpoint == "getMe":
            result = BOT
        elif endpoint in ("sendMessage", "editMessageText"):
            self.sent.append(params)
            result = {
                "message_id": params.get("message_id", len(self.sent)),
                "chat": {"type": "private", "id": 10},
                "date": 1,
                "from": BOT,
                "text": params["text"],
            }
        else:
            assert endpoint == "answerCallbackQuery"
        return 200, json.dumps({"ok": True, "result": result}).encode()


@pytest.fixture
async def app() -> AsyncIterator[Application]:
    transport = TelegramStub()
    app = Application.builder().token("100:test").request(transport).build()
    config = BotConfig(
        telegram_bot_token="100:test",
        lubelogger_url="http://test",
        allowed_user_ids=[10, 11],
        _env_file=None,
    )
    register_handlers(app, config)
    store = AsyncMock()
    store.get_language.return_value = "en"
    store.get_active_vehicle.return_value = 5
    app.bot_data.update(
        config_store=store,
        allowed_user_ids=[10, 11],
        lubelogger_client=AsyncMock(),
        queue_service=AsyncMock(),
    )

    async def capture(update: object, context: CallbackContext) -> None:
        transport.errors.append(context.error)

    app.add_error_handler(capture)
    async with app:
        yield app
    assert not transport.errors


async def send(
    app: Application,
    text: str,
    *,
    button: bool = False,
    chat: int = 10,
    user: int = 10,
    message_id: int | None = None,
) -> dict[str, Any]:
    transport = app.bot.request
    sender = {**USER, "id": user}
    message = {
        "message_id": message_id if message_id is not None else len(transport.sent),
        "chat": {"type": "private" if chat > 0 else "supergroup", "id": chat},
        "date": 1,
        "from": sender,
        "text": text,
    }
    data: dict[str, Any] = {"update_id": 1}
    if button:
        data["callback_query"] = {
            "id": "1",
            "from": sender,
            "chat_instance": "a",
            "message": {**message, "from": BOT},
            "data": text,
        }
    else:
        if text.startswith("/"):
            message["entities"] = [
                {"type": "bot_command", "offset": 0, "length": len(text.split()[0])}
            ]
        data["message"] = message
    await app.process_update(Update.de_json(data, app.bot))
    if transport.errors:
        raise transport.errors[0]
    return transport.sent[-1]


@pytest.mark.parametrize("exit_action", ["menu:cancel", "menu:home", "/cancel", "/start"])
async def test_switch_and_exit(app: Application, exit_action: str) -> None:
    await send(app, "/fuel")
    await send(app, "fuel_date_today", button=True)
    assert "fuel_date" in app.user_data[10]
    await send(app, "/service")
    assert "fuel_date" not in app.user_data[10]
    await send(app, "100")
    assert "service_odometer" in app.user_data[10]
    await send(app, exit_action, button=not exit_action.startswith("/"))
    assert not app.user_data[10]
    before = len(app.bot.request.sent)
    await send(app, "Oil change")
    assert len(app.bot.request.sent) == before


async def test_vehicle_card_preserves_partial_history(app: Application) -> None:
    from bot.exceptions import LubeLoggerUnreachableError
    from bot.models.responses import Vehicle

    client = app.bot_data["lubelogger_client"]
    client.get_vehicles.return_value = [Vehicle(id=5, make="A & B")]
    client.get_latest_odometer.return_value = {"odometer": 32005, "date": "2026-02-01"}
    client.get_latest_gas_record.return_value = None
    card = await send(app, "menu:card", button=True)
    assert all(value in card["text"] for value in ("A & B", "32005", "No fuel records"))
    client.get_latest_gas_record.side_effect = LubeLoggerUnreachableError()
    card = await send(app, "menu:card", button=True)
    assert "32005" in card["text"]
    client.get_vehicles.side_effect = LubeLoggerUnreachableError()
    assert "#5" in (await send(app, "menu:card", button=True))["text"]


@pytest.mark.parametrize("vehicle", [None, 99])
async def test_missing_vehicle_skips_history(app: Application, vehicle: int | None) -> None:
    app.bot_data["config_store"].get_active_vehicle.return_value = vehicle
    client = app.bot_data["lubelogger_client"]
    client.get_vehicles.return_value = []
    card = await send(app, "menu:card", button=True)
    assert "menu:vehicle" in str(card["reply_markup"])
    client.get_latest_odometer.assert_not_awaited()
    client.get_latest_gas_record.assert_not_awaited()


@pytest.mark.parametrize(
    ("kind", "field"),
    [
        ("odo", "odo_vehicle_override"),
        ("service", "service_vehicle_id"),
        ("fuel", "fuel_vehicle_id"),
    ],
)
async def test_quick_entry_and_back(app: Application, kind: str, field: str) -> None:
    from bot.models.responses import Vehicle

    client = app.bot_data["lubelogger_client"]
    client.get_vehicles.return_value = [Vehicle(id=5)]
    client.get_latest_gas_record.return_value = None
    client.get_latest_odometer.return_value = None
    card = await send(app, "menu:card", button=True)
    data = f"add:{kind}:5"
    assert data in str(card["reply_markup"])
    prompt = await send(app, data, button=True)
    assert app.user_data[10][field] == 5
    assert "menu:card" in str(prompt["reply_markup"])
    await send(app, "menu:card", button=True)
    assert not app.user_data[10]


async def test_quick_action_from_previous_vehicle(app: Application) -> None:
    result = await send(app, "add:odo:4", button=True)
    assert "changed" in result["text"]
    assert not app.user_data[10]


@pytest.mark.parametrize("lang", ["en", "it"])
async def test_all_help_examples_are_read_only(app: Application, lang: str) -> None:
    from bot.command_catalog import COMMAND_CATALOG
    from bot.i18n import get_text

    app.bot_data["config_store"].get_language.return_value = lang
    page = await send(app, "/help")
    for spec in COMMAND_CATALOG:
        data = "menu:example:" + spec.name
        assert data in str(page["reply_markup"])
        example = await send(app, data, button=True)
        assert f"<code>/{spec.name}" in example["text"]
        assert "help_hint_" not in example["text"]
        assert get_text("menu_back", lang) in str(example["reply_markup"])
        page = await send(app, "menu:help", button=True)
    assert not app.user_data[10]
    assert not app.bot_data["lubelogger_client"].mock_calls


@pytest.mark.parametrize(("command", "action"), [("lang", "lang:it"), ("vehicle", "vehicle:5")])
async def test_group_selector_owner_chat_message_and_replay(
    app: Application, command: str, action: str
) -> None:
    from bot.models.responses import Vehicle

    app.bot_data["lubelogger_client"].get_vehicles.return_value = [Vehicle(id=5)]
    store = app.bot_data["config_store"]
    page = await send(app, f"/{command}@log_bot", chat=-101)
    data = "group:" + action
    assert data in str(page["reply_markup"])
    for user, chat, msg, value in [
        (11, -101, 1, data),
        (10, -102, 1, data),
        (10, -101, 2, data),
        (10, -101, 1, action),
        (10, 10, 1, data),
        (10, -101, 1, "group:vehicle:8"),
        (10, -101, 1, "menu:card"),
        (10, -101, 1, "add:fuel:5"),
    ]:
        await send(app, value, button=True, chat=chat, user=user, message_id=msg)
    store.set_language.assert_not_awaited()
    store.set_active_vehicle.assert_not_awaited()
    assert len(app.bot.request.sent) == 1
    for _ in range(2):
        await send(app, data, button=True, chat=-101, message_id=1)
    if command == "lang":
        store.set_language.assert_awaited_once_with(10, "it")
    else:
        store.set_active_vehicle.assert_awaited_once_with(10, 5)
    assert len(app.bot.request.sent) == 2


async def test_group_selector_timeout(app: Application, monkeypatch: pytest.MonkeyPatch) -> None:
    await send(app, "/lang@log_bot", chat=-123)
    monkeypatch.setattr("bot.middleware.group_guard.monotonic", lambda: float("inf"))
    await send(app, "group:lang:it", button=True, chat=-123)
    app.bot_data["config_store"].set_language.assert_not_awaited()
