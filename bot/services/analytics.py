"""Read-only, unit-aware vehicle data."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from bot.services.lubelogger_client import LubeLoggerClient
from bot.units import DisplayUnits


def number(value: object) -> Decimal | None:
    try:
        n = Decimal(str(value).strip().replace(",", "."))
        if n.is_finite() and 0 <= n < 10**16 and n.as_tuple().exponent >= -12:
            return n
    except InvalidOperation:
        pass
    return None


@dataclass(frozen=True)
class Entry:
    day: date
    kind: str
    units: DisplayUnits
    mileage: Decimal | None
    cost: Decimal | None
    volume: Decimal | None
    description: str
    full: bool
    missed: bool


def parse_entry(raw: dict[str, object], kind: str, defaults: DisplayUnits) -> Entry:
    def label(key: str, default: str) -> str:
        value = str(raw.get(key) or default).strip()
        if not value or len(value) > 16 or not value.isprintable():
            raise ValueError("Invalid unit")
        return value

    units = DisplayUnits(
        label("distanceUnit", defaults.distance),
        label("volumeUnit", defaults.volume),
        label("currency", defaults.currency),
    )
    return Entry(
        date.fromisoformat(str(raw.get("date", "")).split("T")[0]),
        kind,
        units,
        number(raw.get("odometer")),
        number(raw.get("cost")),
        number(raw.get("fuelConsumed")),
        str(raw.get("description") or ""),
        str(raw.get("isFillToFull", False)).lower() in ("true", "1"),
        str(raw.get("missedFuelUp", False)).lower() not in ("false", "0"),
    )


async def history(
    client: LubeLoggerClient, vehicle: int, kind: str, defaults: DisplayUnits
) -> list[Entry]:
    records = await client.history(vehicle, kind)
    entries = [parse_entry(row, kind, defaults) for row in records]
    return sorted(entries, key=lambda r: (r.day, r.mileage or 0))


def totals(rows: list[Entry]) -> dict[tuple[str, str], Decimal]:
    result: dict[tuple[str, str], Decimal] = {}
    for r in rows:
        if r.cost is not None:
            key = r.kind, r.units.currency
            result[key] = result.get(key, Decimal(0)) + r.cost
    return result
