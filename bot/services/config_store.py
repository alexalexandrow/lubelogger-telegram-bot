"""User configuration persistence backed by SQLite."""

from __future__ import annotations

from datetime import UTC, datetime

from bot.models.preferences import Preferences
from bot.services.database import get_db


class ConfigStore:
    """Stores per-user preferences (active vehicle, language) in SQLite.

    Each user is identified by their Telegram user ID. Preferences survive
    bot restarts because they are persisted to the local SQLite database.
    """

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path

    async def get_active_vehicle(self, user_id: int) -> int | None:
        """Return the active vehicle ID for the given user, or None if not set."""
        async with get_db(self._db_path) as db:
            cursor = await db.execute(
                "SELECT active_vehicle_id FROM user_config WHERE user_id = ?",
                (user_id,),
            )
            row = await cursor.fetchone()
            if row is None:
                return None
            return row["active_vehicle_id"]

    async def set_active_vehicle(self, user_id: int, vehicle_id: int) -> None:
        """Store the active vehicle ID for the given user (upsert)."""
        now = datetime.now(UTC).isoformat()
        async with get_db(self._db_path) as db:
            await db.execute(
                """INSERT INTO user_config (user_id, active_vehicle_id, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    active_vehicle_id = excluded.active_vehicle_id,
                    updated_at = excluded.updated_at""",
                (user_id, vehicle_id, now),
            )
            await db.commit()

    async def get_language(self, user_id: int) -> str:
        """Return the language preference for the given user, defaulting to 'en'."""
        async with get_db(self._db_path) as db:
            cursor = await db.execute(
                "SELECT language FROM user_config WHERE user_id = ?",
                (user_id,),
            )
            row = await cursor.fetchone()
            if row is None:
                return "en"
            return row["language"]

    async def set_language(self, user_id: int, language: str) -> None:
        """Store the language preference for the given user (upsert)."""
        now = datetime.now(UTC).isoformat()
        async with get_db(self._db_path) as db:
            await db.execute(
                """INSERT INTO user_config (user_id, language, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    language = excluded.language,
                    updated_at = excluded.updated_at""",
                (user_id, language, now),
            )
            await db.commit()

    async def put_draft(self, user: int, token: str, data: str) -> None:
        async with get_db(self._db_path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO entry_drafts_v1 VALUES (?,?,?)", (user, token, data)
            )
            await db.commit()

    async def get_draft(self, user: int) -> str | None:
        async with get_db(self._db_path) as db:
            rows = await db.execute_fetchall(
                "SELECT data FROM entry_drafts_v1 WHERE user_id=?", (user,)
            )
            return rows[0][0] if rows else None

    async def discard_draft(self, user: int, token: str | None = None) -> bool:
        """Consume the exact review before sending it, including across restarts."""
        async with get_db(self._db_path) as db:
            cursor = await db.execute(
                "DELETE FROM entry_drafts_v1 WHERE user_id=? AND (? IS NULL OR token=?)",
                (user, token, token),
            )
            await db.commit()
            return cursor.rowcount == 1

    async def preferences(self, user: int, *, initial_language: str | None = None) -> Preferences:
        async with get_db(self._db_path) as db:
            rows = await db.execute_fetchall(
                """SELECT p.data, u.user_id FROM (SELECT ? AS user_id) AS sender
                   LEFT JOIN preferences_v1 p USING (user_id)
                   LEFT JOIN user_config u USING (user_id)""",
                (user,),
            )
            data, profile = rows[0]
            if initial_language is not None and profile is None and data is None:
                await db.execute(
                    """INSERT INTO user_config(user_id, language, updated_at)
                       VALUES (?,?,?) ON CONFLICT(user_id) DO NOTHING""",
                    (user, initial_language, datetime.now(UTC).isoformat()),
                )
                await db.commit()
            return Preferences.model_validate_json(data) if data is not None else Preferences()

    async def save_preferences(
        self, user: int, preferences: Preferences, *, language: str | None = None
    ) -> None:
        async with get_db(self._db_path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO preferences_v1 VALUES (?,?)",
                (user, preferences.model_dump_json()),
            )
            if language is not None:
                await db.execute(
                    """INSERT INTO user_config(user_id,language,updated_at)
                    VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET
                    language=excluded.language,updated_at=excluded.updated_at""",
                    (user, language, datetime.now(UTC).isoformat()),
                )
            await db.commit()
