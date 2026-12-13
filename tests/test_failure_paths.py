"""API, delivery and storage failures with synthetic records."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from bot.exceptions import LubeLoggerResponseError, LubeLoggerUnreachableError
from bot.services.assistance import last_mileage
from bot.services.lubelogger_client import LubeLoggerClient, _decode_api_response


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
