"""Remaining failure and navigation paths identified by branch reports."""

import json
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from telegram.ext import Application, ExtBot

from bot import config, health
from bot.command_catalog import CommandSpec
from bot.handlers import fuel, records, service, settings
from bot.handlers import help as help_handler
from bot.i18n import get_text
from bot.models.draft import Draft
from bot.models.payloads import _format_lubelogger_decimal
from bot.models.validators import OdometerRecordModel
from tests.test_dispatch import app, confirm, send, settings_store
from tests.test_record_edges import dialog

__all__ = ["app"]


def test_reject_empty_id_list_and_format_integer() -> None:
    with pytest.raises(ValueError, match="Telegram IDs"):
        config._parse_comma_ids(" , , ")
    assert _format_lubelogger_decimal(1e20) == "100000000000000000000"


def test_help_visibility_and_custom_usage() -> None:
    commands = [
        CommandSpec("hidden", "help_fuel", show_in_help=False),
        CommandSpec("custom", "help_fuel", "usage_fuel"),
    ]
    with patch.object(help_handler, "COMMAND_CATALOG", commands):
        text = help_handler.build_help_message("en")
    assert "/hidden" not in text and "/custom <code>Usage: /fuel" in text


async def test_error_fallbacks(app: Application) -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError) as exc:
        OdometerRecordModel(date=[], odometer=1)
    assert service._validation_error_to_message(exc.value, "en") == get_text(
        "unexpected_error", "en"
    )
    with pytest.raises(ValidationError) as exc:
        Draft.model_validate({})
    assert fuel._map_validation_error(exc.value, "en") == get_text("unexpected_error", "en")
    update, ctx = dialog(app)
    update.effective_chat = SimpleNamespace(type="supergroup")
    assert await records.quick_entry(update, ctx) is None
    update.callback_query.data = "lang:invalid"
    with patch.object(settings, "show") as show:
        await settings.lang_callback(update, ctx)
        assert show.await_args.args[1] == get_text("invalid_language", "en")
    app.bot_data["config_store"].set_language.assert_not_awaited()


async def test_unknown_actions_and_queue_errors(app: Application) -> None:
    from bot.exceptions import LubeLoggerResponseError

    store = app.bot_data["config_store"]
    queue = app.bot_data["queue_service"]
    queue.get_pending_count.return_value = {}
    queue.get_failed_count.return_value = 2
    for cmd in ("/queue", "/status"):
        assert get_text("queue_review", "en", count=2) in (await send(app, cmd))["text"]
    client = app.bot_data["lubelogger_client"]
    client.get_latest_odometer.side_effect = LubeLoggerResponseError("private")
    client.get_vehicles.side_effect = ValueError
    for cmd in ("menu:odo", "menu:card"):
        assert get_text("lubelogger_error", "en") in (await send(app, cmd, button=True))["text"]
    for cmd in ("menu:example:unknown", "menu:unknown", "menu:pref:unknown"):
        await send(app, cmd, button=True)
    store.save_preferences.assert_not_awaited()


@pytest.mark.parametrize("count", [0, 1, 2, 5, 6])
async def test_resume_steps(app: Application, tmp_path: Path, count: int) -> None:
    store = await settings_store(app, tmp_path)
    fields = dict(
        fuel_vehicle_id=5,
        fuel_date="2020-01-01",
        fuel_odometer=100,
        fuel_liters=5,
        fuel_cost=2,
        fuel_is_fill_to_full=True,
    )
    selected = dict(list(fields.items())[:count])
    app.user_data[10]["unrelated"] = 1
    await store.put_draft(10, "x", json.dumps({"guided": selected}))
    result = await send(app, "/resume")
    assert app.user_data[10]["unrelated"] == 1
    if count == 0:
        assert get_text("no_draft", "en") in result["text"]
    else:
        assert all(app.user_data[10][k] == v for k, v in selected.items())
        if count != 2:
            assert "reply_markup" in result


async def test_review_edit_boundaries(app: Application) -> None:
    await send(app, "/service 123 Oil 1")
    original = app.user_data[10]["review"]
    await confirm(app, "edit:invalid")
    assert "editing" not in app.user_data[10]
    await confirm(app, "edit:description")
    result = await send(app, "😀" * 2100)
    assert result["text"] == get_text("review_long", "en")
    assert app.user_data[10]["review"] == original
    assert app.user_data[10]["editing"] == "description"


async def test_other_owner_draft(app: Application, tmp_path: Path) -> None:
    store = await settings_store(app, tmp_path)
    draft = Draft.create(11, 11, 5, OdometerRecordModel(odometer=10))
    await send(app, "/settings")
    await store.put_draft(10, draft.token, draft.model_dump_json())
    before = len(app.bot.request.sent)
    await send(app, "/resume")
    assert len(app.bot.request.sent) == before


async def test_long_report_split(app: Application) -> None:
    with patch("bot.handlers.report.summary", return_value=["x" * 4100]):
        await send(app, "/report")
    messages = [m["text"] for m in app.bot.request.sent]
    assert all(len(m) <= 2000 for m in messages)
    assert "".join(messages).endswith("x" * 4100)


async def test_poll_marker_failure(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    bot = health.PollingBot("123:test")
    with (
        patch.object(ExtBot, "get_updates", return_value=()),
        patch.object(health, "refresh", side_effect=OSError("storage")) as refresh,
    ):
        for mode in ("0", "1"):
            monkeypatch.setenv("BOT_HEALTHCHECK", mode)
            assert await bot.get_updates() == ()
        refresh.assert_called_once()
    assert "Cannot update poll heartbeat" in caplog.text


@pytest.mark.parametrize(
    ("name", "code"), [("health", 1), ("selfcheck", 1), ("migration", 2), ("main", 1)]
)
def test_cli_entrypoints(
    name: str, code: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tempfile.gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr("bot.heartbeat.fresh", lambda path: False)
    monkeypatch.setattr(
        sys, "argv", [name, "--health"] if name == "selfcheck" else [name, str(tmp_path)]
    )
    with (
        patch("bot.config.load_config", side_effect=config.ConfigurationError("invalid")),
        pytest.raises(SystemExit) as exc,
    ):
        runpy.run_path(str(Path(config.__file__).parent / (name + ".py")), run_name="__main__")
    assert exc.value.code == code
