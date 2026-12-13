"""Non-blocking, advisory checks for record entry."""

import asyncio
from decimal import Decimal, InvalidOperation

from bot.exceptions import BotError
from bot.services.lubelogger_client import LubeLoggerClient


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
