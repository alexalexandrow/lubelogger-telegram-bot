"""Read server reminders without inferring completion or changing the server."""

from dataclasses import dataclass
from datetime import date

from bot.regional import display_date, number
from bot.services.lubelogger_client import LubeLoggerClient


@dataclass(frozen=True)
class Reminder:
    identifier: int
    description: str
    deadline: str
    mileage: int | None
    remaining: int | None
    days: int | None

    def due(self, today: date) -> bool:
        try:
            by_date = date.fromisoformat(self.deadline.split("T")[0]) <= today
        except ValueError:
            # Never guess whether a localized date is day-first or month-first.
            by_date = self.days is not None and self.days <= 0
        return by_date or (self.remaining is not None and self.remaining <= 0)

    def label(self, unit: str, lang: str = "en") -> str:
        details = [self.description, display_date(self.deadline, lang)]
        if self.mileage is not None:
            details.append(f"{number(self.mileage, lang)} {unit}")
        return " · ".join(filter(None, details))


async def reminders(client: LubeLoggerClient, vehicle: int) -> list[Reminder]:
    result = []
    for row in await client.reminders(vehicle):
        r = {k.lower(): v for k, v in row.items()}
        if str(r.get("vehicleid", vehicle)) != str(vehicle):
            continue
        metric = str(r.get("usermetric") or r.get("metric")).lower()
        by_date = metric in ("date", "both")
        by_odo = metric in ("odometer", "both")
        if not by_date and not by_odo:
            continue
        result.append(
            Reminder(
                int(str(r["id"] if "id" in r else "")),
                " ".join(str(r.get("description", "")).split())[:120],
                str(r.get("duedate") or "")[:32] if by_date else "",
                int(str(r.get("dueodometer"))) if by_odo else None,
                int(str(r.get("duedistance"))) if by_odo else None,
                int(str(r.get("duedays"))) if by_date and r.get("duedays") is not None else None,
            )
        )
    return result
