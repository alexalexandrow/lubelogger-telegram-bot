"""Private reports for permitted vehicles."""

import asyncio

from telegram import Update
from telegram.ext import ContextTypes

from bot.exceptions import BotError
from bot.handlers.access import active_vehicle, permitted
from bot.handlers.personal import labels
from bot.handlers.screens import show
from bot.i18n import get_text
from bot.models.validators import record_today
from bot.regional import display_date, money, number
from bot.services.analytics import (
    Entry,
    consumption,
    fuel_per_distance,
    history,
    monthly,
    period_key,
    select_period,
    totals,
)
from bot.units import get_display_units

KINDS = ("fuel", "service")


def summary(rows: list[Entry], lang: str) -> list[str]:
    parts = []
    for (kind, currency), value in sorted(totals(rows).items()):
        amount = money(format(value, ".2f"), currency, lang, space=True)
        parts.append(f"{get_text('hist_' + kind, lang)} · {amount}")
    missing = sum(r.cost is None for r in rows)
    if missing:
        parts.append(f"{get_text('report_incomplete', lang)} · {number(missing, lang)}")
    rates = consumption(rows)
    for unit, rate in rates.items():
        label = get_text("report_consumption", lang)
        parts.append(
            f"{label} · {number(format(rate, '.2f'), lang)} {unit.volume}/100 {unit.distance}"
        )
    if not rates and any(r.kind == "fuel" for r in rows):
        parts.append(get_text("report_gap", lang))
    for unit, rate in fuel_per_distance(rows).items():
        label = get_text("report_per_distance", lang)
        amount = money(format(rate, ".3f"), unit.currency, lang, space=True)
        parts.append(f"{label} · {amount}/{unit.distance}")
    return parts or [get_text("report_empty", lang)]


def chart(rows: list[Entry], lang: str) -> list[str]:
    parts = [get_text("report_chart", lang)]
    for (kind, currency), values in sorted(monthly(rows).items()):
        parts.append(f"{get_text('hist_' + kind, lang)} · {currency}")
        peak = max(values.values())
        for month, value in sorted(values.items()):
            length = max(1, round(value / peak * 12)) if value else 0
            amount = number(format(value, ".2f"), lang)
            parts.append(f"{display_date(month, lang)}  {'█' * length or '·'}  {amount}")
    return parts if len(parts) > 1 else [get_text("report_empty", lang)]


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
    args = context.args or []
    vehicles = [vehicle]
    if args[:1] == ["compare"]:
        other = args[1] if len(args) > 1 else ""
        if (
            not other.isascii()
            or not other.isdigit()
            or len(other) > 18
            or int(other) <= 0
            or int(other) == vehicle
            or not permitted(context, user, int(other))
        ):
            await show(update, get_text("vehicle_not_found", lang), lang)
            return
        vehicles.append(int(other))
        args = args[2:]
    plot = args[:1] == ["chart"]
    key = period_key((args[1:] or [str(record_today().year)]) if plot else args)
    if key is None:
        await show(update, get_text("report_use", lang), lang)
        return
    try:
        sections = []
        for target in vehicles:
            rows = select_period(await load_rows(context, target), key)
            title = get_text(
                "report_title", lang, vehicle=target, period=key or get_text("report_all", lang)
            )
            lines = chart(rows, lang) if plot else summary(rows, lang)
            sections.append("\n".join([title, *lines]))
        text = "\n\n".join(sections)
    except (ValueError, BotError):
        text = get_text("lubelogger_error", lang)
    while len(text) > 2000:
        cut = text.rfind("\n", 0, 2000)
        if cut < 1:
            cut = 2000
        await update.message.reply_text(text[:cut])
        text = text[cut:].lstrip("\n")
    await show(update, text, lang)
