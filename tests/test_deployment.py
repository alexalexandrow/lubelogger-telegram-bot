"""Reproduce the two-deployment boundary without contacting either server."""

from datetime import UTC, datetime
from pathlib import Path

from bot.services.config_store import ConfigStore
from bot.services.database import init_db
from bot.services.notifications import Subscriptions


async def test_independent_servers(tmp_path: Path) -> None:
    a, b = (str(tmp_path / name / "data.db") for name in ("a", "b"))
    for path in (a, b):
        await init_db(path)
        await ConfigStore(path).set_active_vehicle(10, 5)
    await ConfigStore(a).put_draft(10, "token", "draft for A")
    await Subscriptions(a).configure(10, 5, ["on"], datetime.now(UTC))
    await init_db(b)
    assert await ConfigStore(b).get_draft(10) is None
    assert await Subscriptions(b).all() == []
    assert await ConfigStore(a).get_draft(10) == "draft for A"
    assert len(await Subscriptions(a).all()) == 1
