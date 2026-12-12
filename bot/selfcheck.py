"""Offline diagnostic for disposable catalog test deployments."""

import argparse
import asyncio
import signal
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from bot.config import load_config
from bot.exceptions import ConfigurationError
from bot.heartbeat import fresh, refresh
from bot.services.config_store import ConfigStore
from bot.services.database import init_db

DIAGNOSTIC = Path("/tmp/lubelogger-selfcheck")


async def check_storage(directory: Path) -> None:
    # Keep SQLite and all journal files together on the target filesystem.
    with TemporaryDirectory(prefix=".selfcheck-", dir=directory) as scratch:
        path = str(Path(scratch) / "probe.db")
        await init_db(path)
        store = ConfigStore(path)
        await store.set_active_vehicle(1, 42)
        if await store.get_active_vehicle(1) != 42:
            raise OSError("SQLite round trip failed")


async def run(once: bool) -> None:
    if once:
        await check_storage(Path(load_config().db_path).parent)
        return
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    database = Path(load_config().db_path)
    if database.resolve() == DIAGNOSTIC.resolve():
        raise ConfigurationError("Reserved diagnostic path")
    directory = database.parent
    DIAGNOSTIC.unlink(missing_ok=True)
    try:
        while not stop.is_set():
            await check_storage(directory)
            refresh(DIAGNOSTIC)
            try:
                await asyncio.wait_for(stop.wait(), timeout=30)
            except TimeoutError:
                continue
    finally:
        DIAGNOSTIC.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--health", action="store_true", help="check diagnostic freshness")
    mode.add_argument("--once", action="store_true", help="check once and exit")
    args = parser.parse_args()
    if args.health:
        return 0 if fresh(DIAGNOSTIC) else 1
    try:
        asyncio.run(run(args.once))
    except ConfigurationError:
        print("Invalid configuration. Check required bot settings.", file=sys.stderr)
        return 2
    except (OSError, sqlite3.Error):
        print("Storage check failed. Check DB_PATH directory and write access.", file=sys.stderr)
        return 1
    print("Offline self-check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
