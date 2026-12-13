"""SQLite database initialization and connection management."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite


class SchemaError(RuntimeError):
    """The selected database cannot safely be opened by this bot."""


async def _check_tables(db: aiosqlite.Connection) -> None:
    for table, primary_key, columns in (
        (
            "queue",
            "id",
            "user_id vehicle_id record_type payload status retry_count created_at updated_at",
        ),
        ("user_config", "user_id", "active_vehicle_id language updated_at"),
    ):
        rows = await db.execute_fetchall("SELECT name, pk FROM pragma_table_info(?)", (table,))
        if [name for name, pk in rows if pk] != [primary_key] or not set(columns.split()).issubset(
            name for name, _ in rows
        ):
            raise SchemaError(f"Incompatible {table} table. Check DB_PATH and restore a backup.")


async def _baseline(db: aiosqlite.Connection) -> None:
    """Recognize the 1.1 layout or initialize an empty database."""
    objects = await db.execute_fetchall(
        "SELECT name FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'"
    )
    if objects:
        await _check_tables(db)
    else:
        await db.execute(
            """CREATE TABLE queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                vehicle_id INTEGER NOT NULL,
                record_type TEXT NOT NULL CHECK(record_type IN ('gas', 'service', 'odometer')),
                payload TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending', 'sent', 'failed')),
                retry_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )"""
        )
        await db.execute(
            """CREATE TABLE user_config (
                user_id INTEGER PRIMARY KEY,
                active_vehicle_id INTEGER,
                language TEXT NOT NULL DEFAULT 'en',
                updated_at TEXT NOT NULL
            )"""
        )
    await db.execute("CREATE INDEX IF NOT EXISTS idx_queue_status ON queue(status)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_queue_created ON queue(created_at)")


# Append migrations in order. Never commit or use executescript inside a migration.
_MIGRATIONS = (_baseline,)


async def init_db(db_path: str) -> None:
    """Apply all missing revisions atomically before starting the queue."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(db_path) as db:
        await db.execute("BEGIN IMMEDIATE")
        try:
            version = (await db.execute_fetchall("PRAGMA user_version"))[0][0]
            if not 0 <= version <= len(_MIGRATIONS):
                raise SchemaError(
                    f"Unsupported SQLite schema {version}. Check DB_PATH and the bot version."
                )
            for revision, migrate in enumerate(_MIGRATIONS[version:], start=version + 1):
                await migrate(db)
                await db.execute(f"PRAGMA user_version = {revision}")
            await _check_tables(db)
            await db.execute("""CREATE TABLE IF NOT EXISTS preferences_v1 (
                user_id INTEGER PRIMARY KEY, data TEXT NOT NULL
            )""")
            # Additive extension, independent of the queue and legacy writer layout.
            await db.execute("""CREATE TABLE IF NOT EXISTS entry_drafts_v1 (
                user_id INTEGER PRIMARY KEY, token TEXT NOT NULL, data TEXT NOT NULL
            )""")
            await db.execute("""CREATE TABLE IF NOT EXISTS notifications_v1 (
                user_id INTEGER, vehicle_id INTEGER, options TEXT NOT NULL,
                PRIMARY KEY(user_id, vehicle_id)
            )""")
            await db.commit()
        except BaseException:
            await db.rollback()
            raise
        # Journal mode cannot change inside a transaction. Leave rejected files untouched.
        await db.execute_fetchall("PRAGMA journal_mode=WAL")


@asynccontextmanager
async def get_db(db_path: str) -> AsyncIterator[aiosqlite.Connection]:
    """Async context manager that yields a configured aiosqlite connection.

    Sets row_factory to aiosqlite.Row for dict-like row access.
    """
    db = await aiosqlite.connect(db_path)
    db.row_factory = aiosqlite.Row
    try:
        yield db
    finally:
        await db.close()
