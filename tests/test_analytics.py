from decimal import Decimal

from bot.services.analytics import Entry, parse_entry, totals
from bot.units import DisplayUnits


def entry(odo: int, cost: object = 5, **kwargs: object) -> Entry:
    return parse_entry(
        {
            "date": "2026-01-02",
            "odometer": odo,
            "cost": cost,
            "fuelConsumed": 10,
            "isFillToFull": True,
            **kwargs,
        },
        "fuel",
        DisplayUnits(),
    )


def test_currency_and_missing_cost() -> None:
    rows = [entry(10, "1,1"), entry(20, "0.20"), entry(30, 4, currency="$"), entry(40, "NaN")]
    assert totals(rows) == {("fuel", "€"): Decimal("1.30"), ("fuel", "$"): Decimal(4)}
