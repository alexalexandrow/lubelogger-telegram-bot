"""Regression tests for changing one preference without replacing the row."""

from pathlib import Path

import pytest

from bot.services.config_store import ConfigStore
from bot.services.database import get_db, init_db


@pytest.mark.parametrize("change", ["vehicle", "language"])
async def test_preserve_unrelated_fields(tmp_path: Path, change: str) -> None:
    path = str(tmp_path / "bot.db")
    await init_db(path)
    async with get_db(path) as db:
        await db.execute("ALTER TABLE user_config ADD COLUMN future_pref TEXT DEFAULT 'default'")
        await db.execute("INSERT INTO user_config VALUES (7, 42, 'it', 'previous', 'custom')")
        await db.commit()

    store = ConfigStore(path)
    if change == "vehicle":
        await store.set_active_vehicle(7, 81)
    else:
        await store.set_language(7, "en")

    async with get_db(path) as db:
        row = (await db.execute_fetchall("SELECT * FROM user_config WHERE user_id = 7"))[0]
        assert row["future_pref"] == "custom"
        assert row["active_vehicle_id"] == (81 if change == "vehicle" else 42)
        assert row["language"] == ("en" if change == "language" else "it")
        assert row["updated_at"] != "previous"


async def test_new_user_defaults(tmp_path: Path) -> None:
    path = str(tmp_path / "bot.db")
    await init_db(path)
    store = ConfigStore(path)
    await store.set_active_vehicle(7, 42)
    await store.set_language(8, "it")
    assert await store.get_language(7) == "en"
    assert await store.get_active_vehicle(8) is None
