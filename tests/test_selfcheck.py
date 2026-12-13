"""Exercise the diagnostic without a Telegram or LubeLogger server."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from bot import selfcheck


def invoke(path: Path, **settings: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "bot.selfcheck", "--once"],
        env={
            "DB_PATH": str(path),
            "TELEGRAM_BOT_TOKEN": "dummy-private-value",
            "ALLOWED_USER_IDS": "123",
            "LUBELOGGER_URL": "http://example.invalid",
            "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
            **settings,
        },
        cwd=path.parents[1],
        timeout=10,
        capture_output=True,
        text=True,
    )


async def test_offline_round_trip(tmp_path: Path) -> None:
    database = tmp_path / "bot.db"
    database.write_bytes(b"untouched")
    with patch("socket.socket.connect", side_effect=AssertionError):
        await selfcheck.check_storage(tmp_path)
    assert database.read_bytes() == b"untouched"
    assert list(tmp_path.iterdir()) == [database]


async def test_cleanup_after_failure(tmp_path: Path) -> None:
    with patch.object(selfcheck.ConfigStore, "get_active_vehicle", return_value=None):
        with pytest.raises(OSError, match="round trip"):
            await selfcheck.check_storage(tmp_path)
    assert not os.listdir(tmp_path)


def test_cli(tmp_path: Path) -> None:
    path = tmp_path / "data" / "bot.db"
    assert invoke(path).returncode == 1
    assert not path.parent.exists()
    path.parent.mkdir()
    assert invoke(path).returncode == 0
    assert not os.listdir(path.parent)
    result = invoke(path, ALLOWED_USER_IDS="")
    assert result.returncode == 2
    assert "dummy-private-value" not in result.stderr + result.stdout


def test_independent_health(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from bot import health

    marker = tmp_path / "diagnostic"
    poll = tmp_path / "poll"
    monkeypatch.setattr(health, "HEARTBEAT", poll)
    monkeypatch.setattr(selfcheck, "DIAGNOSTIC", marker)
    monkeypatch.setattr(sys, "argv", ["selfcheck", "--health"])
    assert selfcheck.main() == 1
    selfcheck.refresh(marker)
    assert selfcheck.main() == 0
    assert not health.healthy()
    os.utime(marker, (1, 1))
    health.refresh(poll)
    assert health.healthy()
    assert selfcheck.main() == 1


@pytest.mark.parametrize("result", [None, OSError("disk"), selfcheck.ConfigurationError("invalid")])
def test_once_exit_codes(
    result: Exception | None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["selfcheck", "--once"])
    with patch.object(selfcheck, "run", side_effect=result) as run:
        code = selfcheck.main()
    run.assert_awaited_once_with(True)
    assert code == (0 if result is None else 1 if isinstance(result, OSError) else 2)
    assert bool(capsys.readouterr().err) == bool(result)


async def test_diagnostic_loop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    import signal
    from collections.abc import Awaitable
    from types import SimpleNamespace

    marker = tmp_path / "heartbeat"
    config = SimpleNamespace(db_path=str(marker))
    monkeypatch.setattr(selfcheck, "load_config", lambda: config)
    monkeypatch.setattr(selfcheck, "DIAGNOSTIC", marker)
    loop = asyncio.get_running_loop()
    with patch.object(loop, "add_signal_handler") as register:
        with pytest.raises(selfcheck.ConfigurationError):
            await selfcheck.run(False)
        config.db_path = str(tmp_path / "data.db")
        await selfcheck.run(True)
        assert not marker.exists()
        register.reset_mock()
        calls = 0

        async def tick(wait: Awaitable[bool], timeout: int) -> None:
            nonlocal calls
            calls += 1
            assert timeout == 30 and selfcheck.fresh(marker)
            callbacks = {c.args[0]: c.args[1] for c in register.call_args_list}
            assert set(callbacks) == {signal.SIGINT, signal.SIGTERM}
            if calls == 1:
                future = asyncio.ensure_future(wait)
                future.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await future
                raise TimeoutError
            callbacks[signal.SIGTERM]()
            assert await wait

        with patch.object(asyncio, "wait_for", tick):
            await selfcheck.run(False)
        assert calls == 2
        assert not list(tmp_path.iterdir())
