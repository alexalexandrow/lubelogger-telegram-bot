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
from bot.services.config_store import ConfigStore
from bot.services.database import init_db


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
    directory = Path(load_config().db_path).parent
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    if not once:
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, stop.set)
    while not stop.is_set():
        await check_storage(directory)
        if once:
            return
        try:
            await asyncio.wait_for(stop.wait(), timeout=30)
        except TimeoutError:
            continue


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="check once and exit")
    args = parser.parse_args()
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
