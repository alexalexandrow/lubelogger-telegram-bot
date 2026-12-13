"""Run one stage of the old → candidate → old → candidate SQLite check."""

import asyncio
import sys
from pathlib import Path

from bot.services.config_store import ConfigStore
from bot.services.database import get_db, init_db
from bot.services.queue_service import QueueService

PATH = "/data/bot.db" if sys.argv[2:] == ["--app-db"] else "/data/rollback-test.db"
if "--temporary-dir" in sys.argv:
    PATH = str(Path(sys.argv[-1]) / "test.db")
PAYLOAD = '{"date":"2026-01-01","odometer":12345}'


async def modern_state(store: ConfigStore, write: bool) -> None:
    # Import only on the candidate. Legacy images predate these modules.
    from bot.models.preferences import Preferences
    from bot.services.notifications import Subscriptions

    subscriptions = Subscriptions(PATH)
    preferences = Preferences(timezone="Europe/Riga", volume="kWh", favorite_vehicle=42)
    state = {"until": 12345, "seen": {"1": ["2026-01-01", 100]}, "quiet": [22, 7]}
    if write:
        await store.save_preferences(7, preferences)
        await store.put_draft(7, "probe", PAYLOAD)
        assert await subscriptions.save(7, 42, state, None)
    assert await store.preferences(7) == preferences
    assert await store.get_draft(7) == PAYLOAD
    assert await subscriptions.all() == [(7, 42, state)]


async def probe(stage: str) -> None:
    await init_db(PATH)
    store = ConfigStore(PATH)
    queue = QueueService(PATH, max_retries=2)
    if stage in ("seed", "previous"):
        await store.set_active_vehicle(7, 42)
        await store.set_language(7, "it")
        for retries in range(3):
            item = await queue.enqueue(7, 42, "odometer", PAYLOAD)
            for _ in range(retries):
                await queue.increment_retry(item)
            if retries == 0:
                await queue.mark_sent(item)
            elif retries == 2 and "--v1-0" in sys.argv:
                # v1.0 records terminal failure separately from the retry count.
                await queue.mark_failed(item)
    elif stage == "verify":
        assert await store.get_language(7) == "it"
        assert await store.get_active_vehicle(7) == 42
    elif stage == "upgrade":
        assert await store.get_language(7) == "it"
        assert await store.get_active_vehicle(7) == 42
        await store.set_active_vehicle(7, 81)
        await modern_state(store, write=True)
        # Simulate a future preference stored outside the legacy writer's row.
        async with get_db(PATH) as db:
            await db.execute("CREATE TABLE probe_preferences (user_id INTEGER, unit TEXT)")
            await db.execute("INSERT INTO probe_preferences VALUES (7, 'km')")
            await db.commit()
    elif stage == "rollback":
        assert await store.get_active_vehicle(7) == 81
        await store.set_language(7, "en")
        await store.set_active_vehicle(7, 99)
        await queue.enqueue(7, 99, "odometer", PAYLOAD)
    elif stage == "restore":
        await modern_state(store, write=False)
        assert await store.get_active_vehicle(7) == 99
        assert await store.get_language(7) == "en"
        async with get_db(PATH) as db:
            pref = await db.execute_fetchall("SELECT unit FROM probe_preferences WHERE user_id = 7")
            assert pref[0][0] == "km"
    else:
        raise ValueError(stage)

    async with get_db(PATH) as db:
        assert (await db.execute_fetchall("PRAGMA integrity_check"))[0][0] == "ok"
        revision = (await db.execute_fetchall("PRAGMA user_version"))[0][0]
        assert revision == (0 if stage == "seed" else 1)
        rows = await db.execute_fetchall(
            "SELECT user_id, vehicle_id, status, retry_count, payload FROM queue ORDER BY id"
        )
        expected = [
            (7, 42, "sent", 0, PAYLOAD),
            (7, 42, "pending", 1, PAYLOAD),
            (7, 42, "failed", 2, PAYLOAD),
        ]
        if stage in ("rollback", "restore"):
            expected.append((7, 99, "pending", 0, PAYLOAD))
        assert list(map(tuple, rows)) == expected
    print(f"SQLite {stage} passed, revision {revision}")


asyncio.run(probe(sys.argv[1]))
