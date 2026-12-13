"""Private, explicitly subscribed deliveries. One serialized job per bot."""

import json
import logging
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from telegram.ext import ContextTypes

from bot.handlers.access import permitted
from bot.i18n import get_text
from bot.services.database import get_db
from bot.services.reminders import reminders
from bot.units import get_display_units


class Subscriptions:
    def __init__(self, path: str) -> None:
        self.path = path

    async def all(self) -> list[tuple[int, int, dict]]:
        async with get_db(self.path) as db:
            rows = await db.execute_fetchall(
                "SELECT user_id, vehicle_id, options FROM notifications_v1"
            )
            return [(u, v, json.loads(s)) for u, v, s in rows]

    async def save(self, user: int, vehicle: int, data: dict | None, previous: dict | None) -> bool:
        async with get_db(self.path) as db:
            key = (user, vehicle)
            if data is None:
                cursor = await db.execute(
                    "DELETE FROM notifications_v1 WHERE user_id=? AND vehicle_id=?", key
                )
            elif previous is None:
                cursor = await db.execute(
                    "INSERT OR IGNORE INTO notifications_v1 VALUES (?,?,?)",
                    (*key, json.dumps(data)),
                )
            else:
                cursor = await db.execute(
                    "UPDATE notifications_v1 SET options=? "
                    "WHERE user_id=? AND vehicle_id=? AND options=?",
                    (json.dumps(data), *key, json.dumps(previous)),
                )
            await db.commit()
            return cursor.rowcount == 1

    async def configure(self, user: int, vehicle: int, args: list[str], now: datetime) -> str:
        if args == ["off"]:
            await self.save(user, vehicle, None, None)
            return "notify_off"
        current = next((s for u, v, s in await self.all() if (u, v) == (user, vehicle)), None)
        data = dict(current or {})
        if args == ["on"]:
            data["until"] = 0
        elif (
            len(args) == 2
            and args[0] == "snooze"
            and args[1].isascii()
            and args[1].isdigit()
            and len(args[1]) <= 3
            and 1 <= int(args[1]) <= 720
            and current
        ):
            data.update(until=now.timestamp() + 3600 * int(args[1]), seen={})
        else:
            return "notify_usage"
        if not await self.save(user, vehicle, data, current):
            return "notify_retry"
        return "notify_saved"


async def deliver(
    context: ContextTypes.DEFAULT_TYPE, user: int, vehicle: int, state: dict, now: datetime
) -> None:
    data = context.bot_data

    def allowed() -> bool:
        return user in data["allowed_user_ids"] and permitted(context, user, vehicle)

    if not allowed() or now.timestamp() < state["until"]:
        return
    store = data["config_store"]
    prefs = await store.preferences(user)
    local = now.astimezone(ZoneInfo(prefs.timezone or data["default_zone"]))
    lang = await store.get_language(user)
    units = prefs.labels(get_display_units(data))
    client = data["lubelogger_client"]
    subscriptions = data["subscriptions"]
    items = await reminders(client, vehicle)
    seen = state.get("seen", {})
    for item in items:
        key = str(item.identifier)
        target = [item.deadline, item.mileage]
        if not item.due(local.date()) or seen.get(key) == target:
            continue
        changed = {**state, "seen": {**seen, key: target}}
        if not allowed() or not await subscriptions.save(user, vehicle, changed, state):
            return
        try:
            await context.bot.send_message(
                chat_id=user,
                text=get_text("rem_title", lang, vehicle=vehicle)
                + "\n● "
                + item.label(units.distance),
            )
        except Exception:
            await subscriptions.save(user, vehicle, state, changed)
            raise
        state = changed
        seen = state["seen"]


async def notify(context: ContextTypes.DEFAULT_TYPE) -> None:
    now = datetime.now(UTC)
    for user, vehicle, state in await context.bot_data["subscriptions"].all():
        try:
            await deliver(context, user, vehicle, state, now)
        except Exception:
            logging.getLogger(__name__).warning("Notification check failed, retrying next cycle")
