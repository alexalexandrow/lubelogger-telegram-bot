"""Probe the release container offline using two separate Compose runs."""

import asyncio
import os
import subprocess
import sys
import time
from unittest.mock import AsyncMock, patch

from telegram.ext import ExtBot

from bot.config import BotConfig
from bot.health import HEARTBEAT, PollingBot
from bot.selfcheck import DIAGNOSTIC
from bot.services.config_store import ConfigStore
from bot.services.database import init_db


def check_health(expected: int) -> None:
    assert subprocess.run([sys.executable, "-m", "bot.health"]).returncode == expected


def check_diagnostic() -> None:
    command = [sys.executable, "-m", "bot.selfcheck"]
    with subprocess.Popen(command) as process:
        try:
            deadline = time.monotonic() + 10
            while not DIAGNOSTIC.exists():
                assert process.poll() is None and time.monotonic() < deadline
                time.sleep(0.1)
            subprocess.run([*command, "--health"], check=True, timeout=5)
            check_health(1)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                raise
        assert process.returncode == 0
    assert not DIAGNOSTIC.exists()


async def probe() -> None:
    account = int(sys.argv[2])
    assert os.getuid() == os.getgid() == account
    config = BotConfig()
    assert config.allowed_user_ids == [123456789]
    assert config.db_path == "/data/bot.db"
    store = ConfigStore(config.db_path)
    if sys.argv[1] == "write":
        await init_db(config.db_path)
        await store.set_active_vehicle(123456789, 42)
    else:
        assert await store.get_active_vehicle(123456789) == 42
    info = os.stat(config.db_path)
    assert info.st_uid == info.st_gid == account
    if sys.argv[1] == "write":
        check_diagnostic()
    check_health(1)
    with patch.object(ExtBot, "get_updates", new=AsyncMock(return_value=())):
        await PollingBot("123456:test").get_updates()
    check_health(0)
    stale = time.time() - 120
    os.utime(HEARTBEAT, (stale, stale))
    check_health(1)
    print(f"NAS {sys.argv[1]} passed for {account}:{account}")


asyncio.run(probe())
