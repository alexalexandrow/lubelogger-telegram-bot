"""Offline queue service backed by SQLite for resilient record submission."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from bot.exceptions import LubeLoggerApiError, LubeLoggerResponseError, LubeLoggerUnreachableError
from bot.models.payloads import (
    GasRecordPayload,
    OdometerRecordPayload,
    RecordPayload,
    ServiceRecordPayload,
)
from bot.models.responses import QueueItem
from bot.services.database import get_db

if TYPE_CHECKING:
    from bot.services.lubelogger_client import LubeLoggerClient

logger = logging.getLogger(__name__)


@dataclass
class FlushResult:
    """Result of a queue flush operation.

    The ``sent_items`` and ``failed_items`` lists carry the queue items whose
    status changed during this flush, so callers can notify the submitting user.
    """

    sent: int
    failed: int
    remaining: int
    sent_items: list[QueueItem] = field(default_factory=list)
    failed_items: list[QueueItem] = field(default_factory=list)


class QueueService:
    """Manages an offline queue of records waiting to be sent to LubeLogger.

    Records are persisted in SQLite and processed in FIFO order. When LubeLogger
    is unreachable, processing stops. On API errors, retry count is incremented
    and items are marked failed after max_retries attempts.
    """

    def __init__(
        self,
        db_path: str,
        max_retries: int = 3,
        *,
        allowed_users: list[int] | None = None,
        vehicle_access: dict[int, list[int]] | None = None,
    ) -> None:
        self._users = set(allowed_users) if allowed_users is not None else None
        self._access = vehicle_access or {}
        self._db_path = db_path
        self.max_retries = max_retries
        self._flush_lock = asyncio.Lock()

    async def enqueue(self, user_id: int, vehicle_id: int, record_type: str, payload: str) -> int:
        """Add a record to the offline queue.

        Args:
            user_id: Telegram user ID who submitted the record.
            vehicle_id: Target LubeLogger vehicle ID.
            record_type: One of 'gas', 'service', 'odometer'.
            payload: JSON-serialized payload model.

        Returns:
            The ID of the newly created queue item.
        """
        now = datetime.now(UTC).isoformat()
        async with get_db(self._db_path) as db:
            cursor = await db.execute(
                """INSERT INTO queue (user_id, vehicle_id, record_type, payload,
                   status, retry_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'pending', 0, ?, ?)""",
                (user_id, vehicle_id, record_type, payload, now, now),
            )
            await db.commit()
            return cursor.lastrowid  # type: ignore[return-value]

    async def has_pending(self, user: int, vehicle: int, payload: RecordPayload) -> bool:
        kind = next(name for name, model in _PAYLOAD_TYPES.items() if isinstance(payload, model))
        async with (
            get_db(self._db_path) as db,
            db.execute(
                "SELECT payload FROM queue WHERE status='pending' AND user_id=? AND vehicle_id=? "
                "AND record_type=?",
                (user, vehicle, kind),
            ) as rows,
        ):
            async for row in rows:
                try:
                    if type(payload).model_validate_json(row["payload"]) == payload:
                        return True
                except ValueError:
                    continue
        return False

    async def get_pending(self) -> list[QueueItem]:
        """Retrieve all pending queue items in FIFO order (oldest first).

        Returns:
            List of QueueItem objects ordered by creation time ascending.
        """
        async with get_db(self._db_path) as db:
            cursor = await db.execute(
                "SELECT * FROM queue WHERE status = 'pending' ORDER BY id ASC",
            )
            rows = await cursor.fetchall()
            return [
                QueueItem(
                    id=row["id"],
                    user_id=row["user_id"],
                    vehicle_id=row["vehicle_id"],
                    record_type=row["record_type"],
                    payload=row["payload"],
                    status=row["status"],
                    retry_count=row["retry_count"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
                for row in rows
            ]

    async def mark_sent(self, item_id: int) -> None:
        """Mark a queue item as successfully sent.

        Args:
            item_id: The queue item ID to update.
        """
        now = datetime.now(UTC).isoformat()
        async with get_db(self._db_path) as db:
            await db.execute(
                "UPDATE queue SET status = 'sent', updated_at = ? WHERE id = ?",
                (now, item_id),
            )
            await db.commit()

    async def mark_failed(self, item_id: int) -> None:
        """Mark a queue item as permanently failed.

        Args:
            item_id: The queue item ID to update.
        """
        now = datetime.now(UTC).isoformat()
        async with get_db(self._db_path) as db:
            await db.execute(
                "UPDATE queue SET status = 'failed', updated_at = ? WHERE id = ?",
                (now, item_id),
            )
            await db.commit()

    async def increment_retry(self, item_id: int) -> int:
        """Increment the retry count for a queue item.

        Args:
            item_id: The queue item ID to update.

        Returns:
            The new retry count after incrementing.
        """
        now = datetime.now(UTC).isoformat()
        async with get_db(self._db_path) as db:
            await db.execute(
                """UPDATE queue SET retry_count = retry_count + 1, updated_at = ?,
                   status = CASE WHEN retry_count + 1 >= ? THEN 'failed' ELSE 'pending' END
                   WHERE id = ? AND status = 'pending'""",
                (now, self.max_retries, item_id),
            )
            await db.commit()
            cursor = await db.execute(
                "SELECT retry_count FROM queue WHERE id = ?",
                (item_id,),
            )
            row = await cursor.fetchone()
            return row["retry_count"]  # type: ignore[index]

    async def get_pending_count(self, user_id: int | None = None) -> dict[str, int]:
        """Get the count of pending records grouped by record type.

        Returns:
            A dictionary mapping record_type to count of pending items.
        """
        async with get_db(self._db_path) as db:
            cursor = await db.execute(
                """SELECT record_type, COUNT(*) as count
                FROM queue WHERE status = 'pending' AND (? IS NULL OR user_id = ?)
                GROUP BY record_type""",
                (user_id, user_id),
            )
            rows = await cursor.fetchall()
            return {row["record_type"]: row["count"] for row in rows}

    async def get_failed_count(self, user_id: int) -> int:
        async with get_db(self._db_path) as db:
            cursor = await db.execute(
                "SELECT COUNT(*) FROM queue WHERE status = 'failed' AND user_id = ?", (user_id,)
            )
            row = await cursor.fetchone()
            return row[0]

    async def prune_sent(self, days: int) -> int:
        """Remove only confirmed records older than the retention window."""
        if days <= 0:
            return 0
        cutoff = datetime.now(UTC) - timedelta(days=days)
        async with get_db(self._db_path) as db:
            cursor = await db.execute(
                "DELETE FROM queue WHERE status = 'sent' AND updated_at < ?",
                (cutoff.isoformat(),),
            )
            await db.commit()
            return cursor.rowcount

    async def flush(self, client: LubeLoggerClient) -> FlushResult:
        """Serialize retries so two jobs cannot submit the same pending row."""
        async with self._flush_lock:
            return await self._flush_locked(client)

    async def _flush_locked(self, client: LubeLoggerClient) -> FlushResult:
        pending = await self.get_pending()
        sent_items: list[QueueItem] = []
        failed_items: list[QueueItem] = []
        for item in pending:
            # Hold revoked entries without reading history or consuming retries.
            if self._users is not None and item.user_id not in self._users:
                continue
            if self._access and item.vehicle_id not in self._access.get(item.user_id, ()):
                continue
            try:
                payload = _PAYLOAD_TYPES[item.record_type].model_validate_json(item.payload)
            except (KeyError, ValueError):
                logger.error("Invalid queued payload for item %d", item.id)
                await self.mark_failed(item.id)
                failed_items.append(item)
                continue

            try:
                if not await record_exists(client, item.vehicle_id, payload):
                    await _write_and_verify(client, item.vehicle_id, payload)
            except LubeLoggerUnreachableError:
                # A server outage must not exhaust the retry budget.
                logger.warning("LubeLogger unreachable during queue flush, stopping")
                break
            except (LubeLoggerApiError, LubeLoggerResponseError) as exc:
                logger.warning("Queue item %d: %s", item.id, exc)
                if await self.increment_retry(item.id) >= self.max_retries:
                    failed_items.append(item)
                continue
            await self.mark_sent(item.id)
            sent_items.append(item)

        return FlushResult(
            sent=len(sent_items),
            failed=len(failed_items),
            remaining=len(pending) - len(sent_items) - len(failed_items),
            sent_items=sent_items,
            failed_items=failed_items,
        )


_PAYLOAD_TYPES = {
    "gas": GasRecordPayload,
    "service": ServiceRecordPayload,
    "odometer": OdometerRecordPayload,
}


async def record_exists(client: LubeLoggerClient, vehicle_id: int, payload: RecordPayload) -> bool:
    if isinstance(payload, GasRecordPayload):
        return await client.gas_record_exists(vehicle_id, payload)
    if isinstance(payload, ServiceRecordPayload):
        return await client.service_record_exists(vehicle_id, payload)
    return await client.odometer_record_exists(vehicle_id, payload)


async def _send(client: LubeLoggerClient, vehicle_id: int, payload: RecordPayload) -> None:
    if isinstance(payload, GasRecordPayload):
        await client.add_gas_record(vehicle_id, payload)
    elif isinstance(payload, ServiceRecordPayload):
        await client.add_service_record(vehicle_id, payload)
    else:
        await client.add_odometer_record(vehicle_id, payload)


async def _write_and_verify(
    client: LubeLoggerClient, vehicle_id: int, payload: RecordPayload
) -> None:
    """Verify an uncertain POST even on the last retry, before changing local state."""
    try:
        await _send(client, vehicle_id, payload)
        return
    except LubeLoggerApiError as exc:
        if not exc.is_ambiguous:
            raise
    except (LubeLoggerUnreachableError, LubeLoggerResponseError):
        pass

    try:
        if await record_exists(client, vehicle_id, payload):
            return
    except LubeLoggerApiError as exc:
        # A failed GET does not mean the POST was rejected.
        raise LubeLoggerResponseError("Could not verify previous write") from exc
    raise LubeLoggerResponseError("Write not confirmed by LubeLogger")


async def submit_record(
    client: LubeLoggerClient,
    queue: QueueService,
    user_id: int,
    vehicle_id: int,
    payload: RecordPayload,
) -> bool:
    """Return True for confirmed writes, False when queued. Propagate definite rejection."""
    try:
        await _write_and_verify(client, vehicle_id, payload)
        return True
    except (LubeLoggerUnreachableError, LubeLoggerResponseError):
        pass

    kind = next(name for name, model in _PAYLOAD_TYPES.items() if isinstance(payload, model))
    await queue.enqueue(user_id, vehicle_id, kind, payload.model_dump_json(by_alias=True))
    return False
