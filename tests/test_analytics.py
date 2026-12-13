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


def test_full_intervals_and_gaps() -> None:
    from bot.services.analytics import consumption

    assert consumption([entry(100), entry(200, isFillToFull=False), entry(500)]) == {
        DisplayUnits(): 5
    }
    assert consumption([entry(100), entry(300, missedFuelUp=True)]) == {}
    assert consumption([entry(100), entry(300, missedFuelUp=True), entry(400)]) == {
        DisplayUnits(): 10
    }
    assert consumption([entry(100), entry(100)]) == {}
    assert consumption([entry(100), entry(15)]) == {}
    assert consumption([entry(100), entry(200, volumeUnit="gal")]) == {}
    assert (
        consumption([entry(100), entry(150, fuelConsumed=None, isFillToFull=False), entry(400)])
        == {}
    )


def test_cost_per_distance() -> None:
    from bot.services.analytics import fuel_per_distance

    assert fuel_per_distance([entry(1, 99), entry(51, 5, isFillToFull=False), entry(101, 10)]) == {
        DisplayUnits(): Decimal("0.15")
    }
    assert not fuel_per_distance([entry(1), entry(11, None)])
    assert not fuel_per_distance([entry(1), entry(11, currency="USD")])


def test_month_boundaries() -> None:
    from bot.services.analytics import period_key, select_period

    assert period_key(["2024-02"]) == "2024-02"
    assert period_key(["2024-13"]) is None
    leap = entry(1, date="2024-02-29")
    assert select_period([leap, entry(2, date="2024-03-01")], "2024-02") == [leap]


def test_csv_escaping() -> None:
    import csv
    from io import StringIO

    from bot.handlers.export import csv_file

    data = csv_file([entry(20, description=' =HYPERLINK("bad")\n,è', currency="@x")])
    header, row = csv.reader(StringIO(data.decode("utf-8-sig")))
    assert len(header) == len(row)
    assert row[8].startswith("' =") and row[7] == "'@x"
    assert row[2] == "20"


def test_pdf_export() -> None:
    from bot.handlers.report import summary
    from bot.services.pdf import pdf_report

    rows = [entry(i, date=f"202{year}-{i:02d}-01") for year in range(5) for i in range(1, 13)]
    data = pdf_report(rows, 8, "", "it", summary(rows, "it"))
    assert data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF")
    assert data.count(b"/Type /Page\n") >= 2


def test_energy_isolation() -> None:
    from bot.services.analytics import consumption

    start = entry(0, volumeUnit="kWh")
    end = entry(50, volumeUnit="kWh")
    assert consumption([start, end]) == {DisplayUnits(volume="kWh"): 20}
    assert consumption([start, entry(25), end]) == {}
