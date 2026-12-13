import pytest

from bot.models.draft import Draft, Record
from bot.models.validators import GasRecordModel, OdometerRecordModel, ServiceRecordModel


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
