"""Private personal settings. Group and vehicle permissions stay server-side."""

import secrets
from html import escape

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from bot.exceptions import BotError
from bot.handlers.access import active_vehicle, permitted
from bot.handlers.screens import show
from bot.i18n import get_text
from bot.models.preferences import PreferenceBackup, Preferences
from bot.units import get_display_units


def button(label: str, action: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(label, callback_data="menu:pref:" + action)


async def settings_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE, notice: str = ""
) -> None:
    store = context.bot_data["config_store"]
    user = update.effective_user.id
    lang = await store.get_language(user)
    prefs = await store.preferences(user)
    if update.message and context.args and context.args[0] == "import":
        raw = update.message.text.split(maxsplit=2)
        try:
            backup = PreferenceBackup.model_validate_json(raw[2] if len(raw) == 3 else "")
        except ValueError:
            await update.message.reply_text(get_text("pref_invalid", lang))
            return
        if not can_restore(context, user, backup):
            await update.message.reply_text(get_text("pref_invalid", lang))
            return
        token = secrets.token_urlsafe(12)
        keyboard = InlineKeyboardMarkup(
            [
                [
                    button(get_text("pref_apply", lang), "apply:" + token),
                    InlineKeyboardButton(
                        get_text("menu_cancel", lang), callback_data="menu:settings"
                    ),
                ]
            ]
        )
        mode = "pref_confirm" if backup.preferences.confirm else "pref_direct"
        text = "\n\n".join(
            [get_text("pref_import", lang), get_text(mode, lang), backup.model_dump_json()]
        )
        message = await update.message.reply_text(text, reply_markup=keyboard)
        context.user_data["restore"] = (token, message.message_id, backup)
        return
    if update.message and context.args and context.args[0] == "tz":
        if len(context.args) != 2:
            notice = get_text("pref_zone_invalid", lang)
        else:
            try:
                prefs = prefs.updated(timezone=context.args[1])
            except ValueError:
                notice = get_text("pref_zone_invalid", lang)
            else:
                await store.save_preferences(user, prefs)
    units = prefs.labels(get_display_units(context.bot_data))
    lines = [
        get_text("menu_settings", lang),
        f"{get_text('pref_lang', lang)} · {lang.upper()}",
        f"{get_text('pref_units', lang)} · {units.distance} / {units.volume} / {units.currency}",
    ]
    active = await active_vehicle(context, user)
    favorite = prefs.favorite_vehicle if permitted(context, user, prefs.favorite_vehicle) else None
    lines.extend(
        [
            f"{get_text('pref_active', lang)} · {active or '—'}",
            f"{get_text('pref_favorite', lang)} · {favorite or '—'}",
        ]
    )
    if notice:
        lines.append(notice)
    rows = [[InlineKeyboardButton(get_text("menu_lang", lang), callback_data="menu:lang")]]
    rows.append([button(get_text("pref_units", lang), "units")])
    rows.append(
        [button(get_text("pref_confirm" if prefs.confirm else "pref_direct", lang), "confirm")]
    )
    zone = prefs.timezone or get_text("pref_default", lang)
    rows.append([button(get_text("pref_zone", lang) + " · " + zone, "tz")])
    rows.append([button(get_text("pref_shortcuts", lang), "shortcuts")])
    if active and active != favorite:
        rows.append([button(get_text("pref_pin", lang, vehicle=active), f"pin:{active}")])
    if favorite:
        if active != favorite:
            rows.append([button(get_text("pref_use", lang, vehicle=favorite), f"use:{favorite}")])
        rows.append([button(get_text("pref_clear", lang), "clear")])
    rows.append([button(get_text("pref_export", lang), "export")])
    rows.append([button(get_text("pref_reset", lang), "reset")])
    await show(update, "\n".join(lines), lang, InlineKeyboardMarkup(rows))


async def preference_action(
    update: Update, context: ContextTypes.DEFAULT_TYPE, action: str
) -> None:
    store = context.bot_data["config_store"]
    user = update.effective_user.id
    lang = await store.get_language(user)
    prefs = await store.preferences(user)
    if action == "export":
        if not permitted(context, user, prefs.favorite_vehicle):
            prefs = prefs.updated(favorite_vehicle=None)
        backup = PreferenceBackup(version=1, language=lang, preferences=prefs)
        text = (
            escape(get_text("pref_copy", lang))
            + "\n\n<code>/settings import "
            + escape(backup.model_dump_json(), quote=False)
            + "</code>"
        )
        await show(update, text, lang, html=True, back="settings")
        return
    if action.startswith("apply:"):
        pending = context.user_data.get("restore")
        if not pending or pending[:2] != (action[6:], update.callback_query.message.message_id):
            return
        _, _, backup = context.user_data.pop("restore")
        if not can_restore(context, user, backup):
            await settings_command(update, context, get_text("pref_invalid", lang))
            return
        await store.save_preferences(user, backup.preferences, language=backup.language)
        await settings_command(update, context, get_text("pref_applied", backup.language))
        return
    if action == "shortcuts" or action.startswith("pin_action:"):
        actions = ("fuel", "service", "odo")
        selected = list(prefs.shortcuts)
        kind = action.partition(":")[2]
        if kind in actions:
            if kind in selected:
                selected.remove(kind)
            else:
                selected.append(kind)
            await store.save_preferences(user, prefs.updated(shortcuts=tuple(selected)))
        rows = [
            [
                button(
                    ("✓ " if item in selected else "") + get_text("add_" + item, lang),
                    "pin_action:" + item,
                )
            ]
            for item in actions
        ]
        await show(
            update, get_text("pref_pick", lang), lang, InlineKeyboardMarkup(rows), back="settings"
        )
        return
    zones = ("UTC", "Europe/Riga", "Europe/Rome", "America/New_York", "Asia/Tokyo")
    if action == "tz":
        rows = [[button(zone, "zone:" + zone)] for zone in zones]
        rows.append([button(get_text("pref_default", lang), "zone:default")])
        await show(
            update,
            get_text("pref_zone_info", lang),
            lang,
            InlineKeyboardMarkup(rows),
            back="settings",
        )
        return
    if action.startswith("zone:"):
        name = action[5:]
        if name in (*zones, "default"):
            await store.save_preferences(
                user, prefs.updated(timezone=None if name == "default" else name)
            )
            await settings_command(update, context)
        return
    if action == "confirm":
        keyboard = InlineKeyboardMarkup(
            [
                [button(get_text("pref_confirm", lang), "always")],
                [button(get_text("pref_direct", lang), "warnings")],
            ]
        )
        await show(update, get_text("pref_confirm_info", lang), lang, keyboard, back="settings")
        return
    if action in ("always", "warnings"):
        await store.save_preferences(user, prefs.updated(confirm=action == "always"))
        await settings_command(update, context)
        return
    if action == "units" or action.startswith("unit:"):
        options = {
            "distance": (None, "km", "mi"),
            "volume": (None, "L", "gal", "imp gal", "kWh"),
            "currency": (None, "€", "$", "£", "₽", "CHF", "PLN"),
        }
        field = action.partition(":")[2]
        if field in options:
            choices = options[field]
            value = choices[(choices.index(getattr(prefs, field)) + 1) % len(choices)]
            prefs = prefs.updated(**{field: value})
            await store.save_preferences(user, prefs)
        rows = []
        for key in options:
            label = get_text("pref_" + key, lang)
            current = getattr(prefs, key) or get_text("pref_default", lang)
            rows.append([button(f"{label} · {current} ↻", "unit:" + key)])
        await show(
            update, get_text("pref_labels", lang), lang, InlineKeyboardMarkup(rows), back="settings"
        )
        return
    if action == "clear":
        await store.save_preferences(user, prefs.updated(favorite_vehicle=None))
        await settings_command(update, context)
        return
    if action.startswith(("pin:", "use:")):
        pin = action.startswith("pin:")
        vehicle = await active_vehicle(context, user) if pin else prefs.favorite_vehicle
        if not permitted(context, user, vehicle) or action.partition(":")[2] != str(vehicle):
            await settings_command(update, context, get_text("card_changed", lang))
            return
        if pin:
            await store.save_preferences(user, prefs.updated(favorite_vehicle=vehicle))
        else:
            try:
                vehicles = await context.bot_data["lubelogger_client"].get_vehicles()
            except (BotError, ValueError, TypeError):
                await settings_command(update, context, get_text("lubelogger_error", lang))
                return
            if not any(v.id == vehicle for v in vehicles):
                await settings_command(update, context, get_text("vehicle_not_found", lang))
                return
            await store.set_active_vehicle(user, vehicle)
        await settings_command(update, context)
        return
    if action == "reset":
        keyboard = InlineKeyboardMarkup([[button(get_text("pref_reset", lang), "reset_yes")]])
        await show(update, get_text("pref_sure", lang), lang, keyboard, back="settings")
        return
    if action == "reset_yes":
        await store.save_preferences(user, Preferences())
        await settings_command(update, context, get_text("pref_reset_done", lang))


def can_restore(context: ContextTypes.DEFAULT_TYPE, user: int, backup: PreferenceBackup) -> bool:
    vehicle = backup.preferences.favorite_vehicle
    return vehicle is None or permitted(context, user, vehicle)
