"""Polling liveness and local record dates."""

import os
import time
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from telegram.error import TimedOut
from telegram.ext import ExtBot

from bot import health
from bot.models import validators


async def test_poll_heartbeat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "heartbeat"
    monkeypatch.setattr(health, "HEARTBEAT", path)
    monkeypatch.setenv("BOT_HEALTHCHECK", "1")
    bot = health.PollingBot("123:test")
    assert not health.healthy()
    with patch.object(ExtBot, "get_updates", return_value=()):
        assert await bot.get_updates() == ()
    assert health.healthy()
    old = time.time() - 120
    os.utime(path, (old, old))
    with patch.object(ExtBot, "get_updates", side_effect=TimedOut):
        with pytest.raises(TimedOut):
            await bot.get_updates()
    assert not health.healthy()


@pytest.mark.parametrize(("month", "hour"), [(1, 22), (7, 21)])
def test_riga_midnight_and_dst(month: int, hour: int, monkeypatch: pytest.MonkeyPatch) -> None:
    instant = datetime(2026, month, 1, hour, 15, tzinfo=UTC)
    monkeypatch.setattr(validators, "_record_zone", None)
    validators.set_record_timezone("Europe/Riga")
    with patch.object(validators, "datetime", wraps=datetime) as clock:
        clock.now.side_effect = instant.astimezone
        today = f"2026-{month:02}-02"
        assert validators.OdometerRecordModel(odometer=10).date == today
        assert validators.ServiceRecordModel(odometer=10, cost=0, description="Oil").date == today
        assert validators.GasRecordModel(odometer=10, liters=1, cost=0).date == today
        assert validators.validate_fuel_date(today) == today
        with pytest.raises(ValueError):
            validators.validate_fuel_date(f"2026-{month:02}-03")


@pytest.mark.parametrize(("age", "expected"), [(-1, False), (0, True), (89, True), (90, False)])
def test_marker_age(tmp_path: Path, age: int, expected: bool) -> None:
    path = tmp_path / "marker"
    health.refresh(path)
    with patch("bot.heartbeat.time.time", return_value=path.stat().st_mtime + age):
        assert health.fresh(path) is expected


def test_reject_invalid_marker(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.touch()
    marker = tmp_path / "marker"
    marker.symlink_to(target)
    assert not health.fresh(tmp_path)
    assert not health.fresh(marker)
    with pytest.raises(OSError):
        health.refresh(marker)
    marker.unlink()
    marker.hardlink_to(target)
    assert not health.fresh(marker)
    with pytest.raises(OSError):
        health.refresh(marker)
