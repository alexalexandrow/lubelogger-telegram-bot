from pathlib import Path

import pytest

from bot.models.preferences import Preferences
from bot.services.config_store import ConfigStore
from bot.services.database import init_db


async def test_preferences_survive_legacy_writes(tmp_path: Path) -> None:
    path = str(tmp_path / "data.db")
    await init_db(path)
    store = ConfigStore(path)
    first = Preferences(distance="mi", confirm=False, shortcuts=("odo", "fuel"))
    second = Preferences(volume="gal", timezone="Europe/Riga")
    await store.save_preferences(10, first)
    await store.save_preferences(11, second)
    await store.set_language(11, "it")
    await store.set_active_vehicle(10, 99)
    await init_db(path)
    assert await ConfigStore(path).preferences(10) == first
    assert await ConfigStore(path).preferences(11) == second
    assert await store.preferences(12) == Preferences()


@pytest.mark.parametrize(
    "changes",
    [
        {"owner": 5},
        {"confirm": "no"},
        {"favorite_vehicle": -1},
        {"distance": "bad"},
        {"timezone": "bad/zone"},
        {"shortcuts": ("odo", "odo")},
    ],
)
def test_invalid_preferences(changes: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        Preferences().updated(**changes)


def test_unknown_backup_language() -> None:
    import pytest

    from bot.models.preferences import PreferenceBackup

    with pytest.raises(ValueError, match="Unsupported language"):
        PreferenceBackup.model_validate({"version": 1, "language": "xx", "preferences": {}})
