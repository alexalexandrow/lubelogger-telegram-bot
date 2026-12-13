"""Generated properties for accounting, interval and CSV behavior."""

from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from bot.handlers.export import cell
from bot.services.analytics import consumption, fuel_per_distance, totals
from bot.units import DisplayUnits
from tests.test_analytics import entry


@given(st.lists(st.tuples(st.sampled_from(["€", "£", "$"]), st.integers(0, 10**8)), max_size=30))
def test_money_conservation(purchases: list[tuple[str, int]]) -> None:
    rows = [
        entry(i, Decimal(cents) / 100, currency=currency)
        for i, (currency, cents) in enumerate(purchases)
    ]
    expected = {
        ("fuel", currency): Decimal(sum(cents for symbol, cents in purchases if currency == symbol))
        / 100
        for currency, _ in purchases
    }
    assert totals(rows) == totals(rows[::-1]) == expected


@given(st.integers(0, 10**8), st.lists(st.integers(1, 100), min_size=1, max_size=20))
def test_partial_charges_and_mileage_offset(start: int, quantities: list[int]) -> None:
    rows = [entry(start)]
    for i, quantity in enumerate(quantities, 1):
        rows.append(
            entry(
                start + i * 50,
                quantity * 2,
                fuelConsumed=quantity,
                isFillToFull=i == len(quantities),
            )
        )
    distance = 50 * len(quantities)
    assert consumption(rows) == {DisplayUnits(): Decimal(100 * sum(quantities)) / distance}
    assert fuel_per_distance(rows) == {DisplayUnits(): Decimal(2 * sum(quantities)) / distance}


@given(
    st.text(alphabet=" \t\r\n", max_size=10),
    st.sampled_from(list("=+-@＝＋－＠")),
    st.text(max_size=50),
)
def test_formula_prefixes(space: str, operator: str, tail: str) -> None:
    value = space + operator + tail
    assert cell(value) == "'" + value
