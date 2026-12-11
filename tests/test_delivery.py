"""Exercise ambiguous HTTP outcomes against real queue storage across restarts."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

from bot.exceptions import LubeLoggerApiError
from bot.models.payloads import (
    GasRecordPayload,
    OdometerRecordPayload,
    RecordPayload,
    ServiceRecordPayload,
)
from bot.services.database import get_db, init_db
from bot.services.lubelogger_client import LubeLoggerClient
from bot.services.queue_service import QueueService, submit_record

GAS = GasRecordPayload(date="2026-03-21", odometer=50, fuelConsumed=12, cost=25)
SERVICE = ServiceRecordPayload(date=GAS.date, odometer=50, description="Oil", cost=21.5)
ODO = OdometerRecordPayload(date=GAS.date, odometer=50)
RECORDS = [("gas", GAS), ("service", SERVICE), ("odometer", ODO)]


@pytest.mark.parametrize(("kind", "payload"), RECORDS)
@pytest.mark.parametrize("restart", [False, True])
async def test_lost_write_response(
    tmp_path: Path, kind: str, payload: RecordPayload, restart: bool
) -> None:
    db = str(tmp_path / "queue.db")
    await init_db(db)
    queue = QueueService(db)
    client = LubeLoggerClient("http://test", "")
    remote = payload.model_dump(by_alias=True)
    remote.update(date="2026-03-21T00:00:00", odometer="50")
    if kind == "service":
        remote["cost"] = "21,50"
    replies = [httpx.ReadTimeout("lost")]
    if restart:
        replies.append(httpx.ConnectError("offline"))
    replies.append(httpx.Response(200, json=[remote, {"date": "2026-03-22", "odometer": 52}]))
    request = AsyncMock(side_effect=replies)
    client._client.request = request
    try:
        assert await submit_record(client, queue, 9, 7, payload) is (not restart)
        if restart:
            await init_db(db)
            recovered = QueueService(db)
            results = await asyncio.gather(recovered.flush(client), recovered.flush(client))
            assert sum(result.sent for result in results) == 1
        assert not await queue.get_pending()
        assert [call.args[0] for call in request.await_args_list].count("POST") == 1
        assert request.await_args.args == ("GET", f"/api/vehicle/{kind}records")
        assert request.await_args.kwargs["params"] == {"vehicleId": 7}
    finally:
        await client.close()


@pytest.mark.parametrize(("kind", "payload"), RECORDS)
async def test_rejection_never_confirms_or_requeues_inline(
    tmp_path: Path, kind: str, payload: RecordPayload
) -> None:
    db = str(tmp_path / "test.db")
    await init_db(db)
    queue = QueueService(db, max_retries=1)
    client = LubeLoggerClient("http://test", "")
    rejected = httpx.Response(200, json={"success": False, "message": "invalid"})
    client._client.request = AsyncMock(
        side_effect=[rejected, httpx.Response(200, json=[]), rejected]
    )
    try:
        with pytest.raises(LubeLoggerApiError):
            await submit_record(client, queue, 9, 7, payload)
        assert not await queue.get_pending()
        await queue.enqueue(9, 7, kind, payload.model_dump_json(by_alias=True))
        result = await queue.flush(client)
        assert (result.sent, result.failed, result.remaining) == (0, 1, 0)
    finally:
        await client.close()


@pytest.mark.parametrize("reply", [httpx.Response(403), httpx.Response(200, json=[{}])])
async def test_reconciliation_failure_exhausts_budget(
    tmp_path: Path, reply: httpx.Response
) -> None:
    db = str(tmp_path / "test.db")
    await init_db(db)
    queue = QueueService(db, max_retries=2)
    await queue.enqueue(9, 7, "gas", GAS.model_dump_json(by_alias=True))
    client = LubeLoggerClient("http://test", "")
    client._client.request = AsyncMock(side_effect=[httpx.ConnectError("offline"), reply, reply])
    try:
        assert (await queue.flush(client)).remaining == 1
        assert (await queue.get_pending())[0].retry_count == 0
        assert (await queue.flush(client)).remaining == 1
        assert (await queue.flush(client)).failed == 1
        assert (await queue.flush(client)).failed == 0
        assert await queue.get_failed_count(9) == 1
        assert await queue.get_failed_count(8) == 0
        assert all(call.args[0] == "GET" for call in client._client.request.await_args_list)
    finally:
        await client.close()


async def test_prune_only_old_confirmed_rows(tmp_path: Path) -> None:
    db = str(tmp_path / "test.db")
    await init_db(db)
    queue = QueueService(db)
    for user in (10, 11, 12, 13):
        await queue.enqueue(user, 1, "odometer", ODO.model_dump_json())
    await queue.mark_sent(1)
    await queue.mark_failed(2)
    await queue.mark_sent(4)
    async with get_db(db) as connection:
        await connection.execute("UPDATE queue SET updated_at='2020-01-01' WHERE id < 4")
        await connection.commit()
    assert await queue.prune_sent(0) == 0
    assert await queue.prune_sent(30) == 1
    assert await queue.prune_sent(30) == 0
    assert await queue.get_pending_count(12) == {"odometer": 1}
    assert await queue.get_pending_count(11) == {}
    async with get_db(db) as connection:
        rows = await connection.execute_fetchall("SELECT id, status FROM queue ORDER BY id")
        assert [tuple(row) for row in rows] == [(2, "failed"), (3, "pending"), (4, "sent")]


async def test_different_service_on_same_day_is_sent(tmp_path: Path) -> None:
    db = str(tmp_path / "test.db")
    await init_db(db)
    queue = QueueService(db)
    await queue.enqueue(1, 2, "service", SERVICE.model_dump_json())
    other = SERVICE.model_dump()
    other["description"] = "Tires"
    client = LubeLoggerClient("http://test", "")
    client._client.request = AsyncMock(
        side_effect=[
            httpx.Response(200, json=[other]),
            httpx.Response(200, json={"success": True, "message": "saved"}),
        ]
    )
    try:
        assert (await queue.flush(client)).sent == 1
        assert client._client.request.await_args.args[0] == "POST"
    finally:
        await client.close()


@pytest.mark.parametrize("persisted", [True, False])
async def test_last_attempt_timeout_is_verified(tmp_path: Path, persisted: bool) -> None:
    db = str(tmp_path / "test.db")
    await init_db(db)
    queue = QueueService(db, max_retries=1)
    await queue.enqueue(1, 2, "odometer", ODO.model_dump_json())
    client = LubeLoggerClient("http://test", "")
    client._client.request = AsyncMock(
        side_effect=[
            httpx.Response(200, json=[]),
            httpx.ReadTimeout("lost"),
            httpx.Response(200, json=[ODO.model_dump()] if persisted else []),
        ]
    )
    try:
        result = await queue.flush(client)
        assert result.sent == int(persisted)
        assert result.failed == int(not persisted)
        assert result.remaining == 0
    finally:
        await client.close()
