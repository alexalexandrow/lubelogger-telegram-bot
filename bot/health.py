"""Expose successful Telegram polls to Docker without issuing extra API requests."""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from tempfile import gettempdir

from telegram import Update
from telegram.ext import ExtBot

HEARTBEAT = Path(gettempdir()) / "lubelogger-poll"
MAX_AGE = 90


class PollingBot(ExtBot):
    async def get_updates(self, *args: object, **kwargs: object) -> tuple[Update, ...]:
        updates = await super().get_updates(*args, **kwargs)
        if os.environ.get("BOT_HEALTHCHECK") == "1":
            try:
                # Never follow a link when refreshing the marker in the container tmpfs.
                fd = os.open(
                    HEARTBEAT, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600
                )
                try:
                    os.utime(fd)
                finally:
                    os.close(fd)
            except OSError as exc:
                logging.getLogger(__name__).warning("Cannot update poll heartbeat: %s", exc)
        return updates


def healthy() -> bool:
    try:
        return 0 <= time.time() - HEARTBEAT.lstat().st_mtime < MAX_AGE
    except OSError:
        return False


if __name__ == "__main__":
    raise SystemExit(0 if healthy() else 1)
