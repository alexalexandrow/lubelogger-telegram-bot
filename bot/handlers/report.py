"""Private reports for permitted vehicles."""

import asyncio

from telegram import Update
from telegram.ext import ContextTypes

from bot.exceptions import BotError
from bot.handlers.access import active_vehicle
from bot.handlers.personal import labels
from bot.handlers.screens import show
from bot.i18n import get_text
from bot.services.analytics import (
    Entry,
    consumption,
    fuel_per_distance,
    history,
    period_key,
    select_period,
    totals,
)
from bot.units import get_display_units

KINDS = ("fuel", "service")


def summary(rows: list[Entry], lang: str) -> list[str]:
    parts = []
    for (kind, currency), value in sorted(totals(rows).items()):
        parts.append(f"{get_text('hist_' + kind, lang)} · {currency} {value:.2f}")
    missing = sum(r.cost is None for r in rows)
    if missing:
        parts.append(f"{get_text('report_incomplete', lang)} · {missing}")
    rates = consumption(rows)
    for unit, rate in rates.items():
        label = get_text("report_consumption", lang)
        parts.append(f"{label} · {rate:.2f} {unit.volume}/100 {unit.distance}")
    if not rates and any(r.kind == "fuel" for r in rows):
        parts.append(get_text("report_gap", lang))
    for unit, rate in fuel_per_distance(rows).items():
        label = get_text("report_per_distance", lang)
        parts.append(f"{label} · {unit.currency} {rate:.3f}/{unit.distance}")
    return parts or [get_text("report_empty", lang)]


async def load_rows(context: ContextTypes.DEFAULT_TYPE, vehicle: int) -> list[Entry]:
    client = context.bot_data["lubelogger_client"]
    units = get_display_units(labels(context))
    groups = await asyncio.gather(*(history(client, vehicle, k, units) for k in KINDS))
    return sorted((r for group in groups for r in group), key=lambda r: r.day)


async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user.id
    lang = await context.bot_data["config_store"].get_language(user)
    vehicle = await active_vehicle(context, user)
    if vehicle is None:
        await show(update, get_text("no_vehicle", lang), lang)
        return
    key = period_key(context.args or [])
    if key is None:
        await show(update, get_text("report_use", lang), lang)
        return
    try:
        rows = select_period(await load_rows(context, vehicle), key)
        title = get_text(
            "report_title", lang, vehicle=vehicle, period=key or get_text("report_all", lang)
        )
        text = "\n".join([title, *summary(rows, lang)])
    except (ValueError, BotError):
        text = get_text("lubelogger_error", lang)
    await show(update, text, lang)
