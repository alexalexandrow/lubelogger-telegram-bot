"""Non-blocking, advisory checks for record entry."""

import asyncio
from decimal import Decimal, InvalidOperation

from bot.exceptions import BotError
from bot.models.draft import Draft
from bot.services.lubelogger_client import LubeLoggerClient
from bot.services.queue_service import QueueService, record_exists


async def last_mileage(client: LubeLoggerClient, vehicle: int) -> int | None:
    """Return a positive whole reading, zero for empty history, None for errors."""
    try:
        async with asyncio.timeout(2):
            latest = await client.get_latest_odometer(vehicle)
        if latest is None:
            return 0
        if not isinstance(latest, dict):
            return None
        value = Decimal(str(latest.get("odometer")).replace(",", "."))
        if value.is_finite() and 0 < value < 10**16 and value == value.to_integral_value():
            return int(value)
    except (TimeoutError, BotError, InvalidOperation, ValueError, OverflowError):
        return None
    return None


async def duplicate_warning(
    client: LubeLoggerClient, queue: QueueService, draft: Draft
) -> str | None:
    payload = draft.payload()
    if await queue.has_pending(draft.owner, draft.vehicle, payload) is True:
        return "duplicate_pending"
    try:
        async with asyncio.timeout(2):
            if await record_exists(client, draft.vehicle, payload) is True:
                return "duplicate_remote"
    except (TimeoutError, BotError, ValueError, OverflowError):
        return "duplicate_unknown"
    return None
