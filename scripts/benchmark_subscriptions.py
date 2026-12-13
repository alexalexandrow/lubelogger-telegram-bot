"""Measure subscription updates with synthetic data in a disposable database."""

import asyncio
import statistics
import tempfile
import time
from datetime import UTC, datetime

from bot.services.database import get_db, init_db
from bot.services.notifications import Subscriptions


async def run(path: str) -> None:
    await init_db(path)
    async with get_db(path) as db:
        await db.executemany(
            "INSERT INTO notifications_v1 VALUES (?,5,?)",
            [(u, '{"until": 0}') for u in range(5000)],
        )
        await db.commit()
    sub = Subscriptions(path)
    results = []
    for _ in range(31):
        start = time.perf_counter()
        assert await sub.configure(4999, 5, ["on"], datetime.now(UTC)) == "notify_saved"
        results.append(1000 * (time.perf_counter() - start))
    print(f"Median update time: {statistics.median(results):.3f} ms")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        asyncio.run(run(d + "/t.db"))
