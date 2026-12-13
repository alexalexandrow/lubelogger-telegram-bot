"""API, delivery and storage failures with synthetic records."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from bot.exceptions import LubeLoggerApiError, LubeLoggerResponseError, LubeLoggerUnreachableError
from bot.main import retry_queue_job
from bot.models.payloads import (
    GasRecordPayload,
    OdometerRecordPayload,
    ServiceRecordPayload,
    complete_record,
    record_matches,
)
from bot.services.assistance import last_mileage
from bot.services.database import init_db
from bot.services.lubelogger_client import LubeLoggerClient, _decode_api_response
from bot.services.queue_service import QueueService, submit_record


@pytest.mark.parametrize("body", [b"private", b"[]", b'{"success":[]}'])
def test_bad_write_response(body: bytes, caplog: pytest.LogCaptureFixture) -> None:
    with pytest.raises(LubeLoggerResponseError):
        _decode_api_response(httpx.Response(200, content=body))
    assert "private" not in caplog.text


def test_missing_basic_credential() -> None:
    with pytest.raises(ValueError, match="together"):
        LubeLoggerClient("http://example.invalid", "", username="test")


async def test_reminder_contract(caplog: pytest.LogCaptureFixture) -> None:
    client = LubeLoggerClient("http://example.invalid", "private")
    try:
        with patch.object(
            client._client,
            "request",
            side_effect=[
                httpx.ReadTimeout("private"),
                httpx.Response(200, json=[1]),
                httpx.Response(200, json=[{"id": 7}]),
            ],
        ) as request:
            with pytest.raises(LubeLoggerUnreachableError):
                await client.reminders(5)
            with pytest.raises(LubeLoggerResponseError):
                await client.reminders(5)
            assert await client.reminders(5) == [{"id": 7}]
            assert request.await_args.args == ("GET", "/api/vehicle/reminders")
            assert request.await_args.kwargs["params"] == {"vehicleId": 5}
    finally:
        await client.close()
    assert "private" not in caplog.text


@pytest.mark.parametrize("reading", ["invalid", "inf", "0", "1.5"])
async def test_bad_history_reading(reading: str) -> None:
    row = {"date": "2026-01-01", "odometer": reading}
    assert LubeLoggerClient._record_sort_key(row)[1] == (1 if reading == "1.5" else 0)
    client = AsyncMock()
    client.get_latest_odometer.return_value = row
    assert await last_mileage(client, 5) is None


async def test_uncertain_write_reconciles_once(tmp_path: Path) -> None:
    path = str(tmp_path / "data.db")
    await init_db(path)
    queue = QueueService(path)
    client = AsyncMock()
    client.add_odometer_record.side_effect = LubeLoggerUnreachableError("timeout")
    client.odometer_record_exists.side_effect = [LubeLoggerApiError(503, "offline"), True]
    payload = OdometerRecordPayload(date="2026-01-01", odometer=21)
    assert not await submit_record(client, queue, 10, 5, payload)
    assert await queue.has_pending(10, 5, payload)
    assert not await queue.has_pending(11, 5, payload)
    assert not await queue.has_pending(10, 5, payload.model_copy(update={"odometer": 22}))
    result = await queue.flush(client)
    assert (result.sent, result.failed, result.remaining) == (1, 0, 0)
    client.add_odometer_record.assert_awaited_once()


async def test_invalid_payload_notifies_owner(tmp_path: Path) -> None:
    path = str(tmp_path / "queue.db")
    await init_db(path)
    queue = QueueService(path)
    await queue.enqueue(10, 5, "odometer", "broken")
    assert not await queue.has_pending(10, 5, OdometerRecordPayload(date="2026-01-01", odometer=1))
    store = AsyncMock()
    store.get_language.return_value = "en"
    client = AsyncMock()
    ctx = SimpleNamespace(
        bot=AsyncMock(),
        bot_data=dict(queue_service=queue, config_store=store, lubelogger_client=client),
    )
    await retry_queue_job(ctx)
    await retry_queue_job(ctx)
    assert await queue.get_failed_count(10) == 1
    assert not client.mock_calls
    ctx.bot.send_message.assert_awaited_once()
    assert ctx.bot.send_message.await_args.kwargs["chat_id"] == 10


def test_record_fingerprints() -> None:
    row = dict(date="2026-01-01", odometer=10)
    service = ServiceRecordPayload(**row, description="Oil", cost=5)
    assert not complete_record(service, row)
    assert not record_matches(
        service, {**row, "date": "2025-01-01", "description": "Oil", "cost": 5}
    )
    assert not record_matches(service, {**row, "odometer": 11, "description": "Oil", "cost": 5})
    gas = GasRecordPayload(**row, fuelConsumed=1, cost=5)
    row.update(fuelConsumed="1,0", cost="5")
    assert complete_record(gas, row) and record_matches(gas, row)
    for field, value in [
        ("missedFuelUp", "maybe"),
        ("odometer", None),
        ("cost", True),
        ("fuelConsumed", "bad"),
    ]:
        changed = {**row, field: value}
        assert not complete_record(gas, changed)
        assert not record_matches(gas, changed)
    assert complete_record(gas, {**row, "isFillToFull": False})
    assert not record_matches(gas, {**row, "isFillToFull": False})


async def test_notification_conflict(tmp_path: Path) -> None:
    from datetime import UTC, datetime

    from bot.services.config_store import ConfigStore
    from bot.services.notifications import Subscriptions, deliver

    path = str(tmp_path / "data.db")
    await init_db(path)
    subs = Subscriptions(path)
    now = datetime.now(UTC)

    async def configure(*args: str) -> str:
        return await subs.configure(10, 5, list(args), now)

    assert await configure("on") == "notify_saved"
    assert await configure("quiet", "07-07") == "notify_usage"
    for cmd in [("quiet", "22-07"), ("quiet", "off"), ("outages", "on"), ("outages", "off")]:
        assert await configure(*cmd) == "notify_saved"
    _, _, state = (await subs.all())[0]
    assert "quiet" not in state and "down" not in state
    client = AsyncMock()
    client.health_check.return_value = False
    client.reminders.return_value = [dict(id=1, metric="date", duedate="2000-01-01")]
    ctx = SimpleNamespace(
        bot=AsyncMock(),
        bot_data=dict(
            allowed_user_ids=[10],
            default_zone="UTC",
            config_store=ConfigStore(path),
            subscriptions=subs,
            lubelogger_client=client,
        ),
    )
    with patch.object(subs, "save", return_value=False):
        assert await configure("monthly", "on") == "notify_retry"
    await configure("off")
    for outages in (True, False):
        await deliver(ctx, 10, 5, {**state, "outages": outages}, now)
    ctx.bot.send_message.assert_not_awaited()
    assert await subs.all() == []


async def test_notification_failure_isolated(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    from bot.services.config_store import ConfigStore
    from bot.services.notifications import Subscriptions, notify

    path = str(tmp_path / "data.db")
    await init_db(path)
    subs = Subscriptions(path)
    for user in (10, 11):
        await subs.save(user, 5, dict(until=0), None)
    client = AsyncMock()
    client.reminders.return_value = [
        dict(id=1, metric="date", duedate="2000-01-01"),
        dict(id=2, metric="unsupported"),
    ]
    ctx = SimpleNamespace(
        bot=AsyncMock(),
        bot_data=dict(
            allowed_user_ids=[10, 11],
            default_zone="UTC",
            config_store=ConfigStore(path),
            subscriptions=subs,
            lubelogger_client=client,
        ),
    )
    ctx.bot.send_message.side_effect = [RuntimeError("private"), None, None]
    await notify(ctx)
    await notify(ctx)
    calls = [c.kwargs["chat_id"] for c in ctx.bot.send_message.await_args_list]
    assert set(calls[:2]) == {10, 11} and calls[2:] == calls[:1]
    assert "private" not in caplog.text
