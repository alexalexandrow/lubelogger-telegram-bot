"""Expose successful Telegram polls to Docker without issuing extra API requests."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from tempfile import gettempdir

from telegram import Update
from telegram.ext import ExtBot

from bot.heartbeat import fresh, refresh

HEARTBEAT = Path(gettempdir()) / "lubelogger-poll"


class PollingBot(ExtBot):
    async def get_updates(self, *args: object, **kwargs: object) -> tuple[Update, ...]:
        updates = await super().get_updates(*args, **kwargs)
        if os.environ.get("BOT_HEALTHCHECK") == "1":
            try:
                refresh(HEARTBEAT)
            except OSError as exc:
                logging.getLogger(__name__).warning("Cannot update poll heartbeat: %s", exc)
        return updates


def healthy() -> bool:
    return fresh(HEARTBEAT)


if __name__ == "__main__":
    raise SystemExit(0 if healthy() else 1)
