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
from bot.services.config_store import ConfigStore
from bot.services.database import init_db


def check_health(expected: int) -> None:
    assert subprocess.run([sys.executable, "-m", "bot.health"]).returncode == expected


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
    check_health(1)
    with patch.object(ExtBot, "get_updates", new=AsyncMock(return_value=())):
        await PollingBot("123456:test").get_updates()
    check_health(0)
    stale = time.time() - 120
    os.utime(HEARTBEAT, (stale, stale))
    check_health(1)
    print(f"NAS {sys.argv[1]} passed for {account}:{account}")


asyncio.run(probe())
