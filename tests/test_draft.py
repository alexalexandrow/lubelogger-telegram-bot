from pathlib import Path

import pytest

from bot.models.draft import Draft, Record
from bot.models.validators import GasRecordModel, OdometerRecordModel, ServiceRecordModel
from bot.regional import display_date


@pytest.mark.parametrize(
    "record",
    [
        GasRecordModel(odometer=10, liters=1, cost=0),
        ServiceRecordModel(odometer=42, description="Oil", cost=15),
        OdometerRecordModel(odometer=33),
    ],
)
def test_draft_round_trip(record: Record) -> None:
    draft = Draft.create(1, 1, 7, record)
    restored = Draft.model_validate_json(draft.model_dump_json())
    assert restored.record() == record
    assert restored.payload().odometer == record.odometer
    assert restored.matches(1, 1, draft.token)
    assert not restored.matches(2, 1, draft.token)
    assert not restored.matches(1, 2, draft.token)
    assert not restored.matches(1, 1, "old")
    with pytest.raises(ValueError):
        Draft.create(1, 2, 7, record)
    with pytest.raises(ValueError):
        Draft.model_validate({**draft.model_dump(), "fields": {"odometer": -1}})


@pytest.mark.parametrize("lang", ["en", "it"])
def test_preview(lang: str) -> None:
    from bot.handlers.review import preview
    from bot.units import DisplayUnits

    record = GasRecordModel(
        odometer=756, liters=12.3, cost=45, is_fill_to_full=False, missed_fuel_up=True
    )
    text = preview(Draft.create(10, 10, 8, record), lang, DisplayUnits("mi", "gal", "$"))
    for value in (
        display_date(record.date, lang),
        "756 mi",
        "12.3 gal" if lang == "en" else "12,3 gal",
        "$45" if lang == "en" else "45,0 $",
        "✅",
        "❌",
        "8",
    ):
        assert value in text
    assert "field_" not in text
    service = ServiceRecordModel(odometer=42, description="Oil & filter", cost=19)
    assert service.description in preview(Draft.create(10, 10, 8, service), lang, DisplayUnits())


@pytest.mark.parametrize(("total", "shown"), [(0, "0.000"), (10, "3.333"), (20, "6.667")])
def test_unit_price_display_only(total: int, shown: str) -> None:
    from bot.handlers.review import preview
    from bot.units import DisplayUnits

    record = GasRecordModel(odometer=756, liters=3, cost=total)
    draft = Draft.create(1, 1, 7, record)
    assert f"${shown}/gal" in preview(draft, "en", DisplayUnits("mi", "gal", "$"))
    assert draft.payload().cost == total


async def test_atomic_draft_claim(tmp_path: Path) -> None:
    import asyncio

    from bot.services.config_store import ConfigStore
    from bot.services.database import init_db

    path = str(tmp_path / "data.db")
    await init_db(path)
    store = ConfigStore(path)
    await store.put_draft(10, "token", "data")
    await init_db(path)
    assert not await store.discard_draft(10, "old")
    claims = await asyncio.gather(*(ConfigStore(path).discard_draft(10, "token") for _ in range(2)))
    assert sorted(claims) == [False, True]
