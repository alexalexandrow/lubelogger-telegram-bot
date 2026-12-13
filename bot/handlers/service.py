"""Service record handler — inline args or conversation flow for maintenance records."""

from __future__ import annotations

import math
import re

from pydantic import ValidationError
from telegram import Update
from telegram.ext import (
    BaseHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from bot.exceptions import (
    LubeLoggerApiError,
    ParseError,
)
from bot.handlers.access import permitted
from bot.handlers.personal import labels
from bot.handlers.review import stage
from bot.handlers.screens import clear_prompt, mileage_input, mileage_prompt, prompt
from bot.i18n import get_text, get_text_with_units
from bot.models.payloads import ServiceRecordPayload
from bot.models.validators import ServiceRecordModel
from bot.services.command_parser import CommandParser
from bot.services.config_store import ConfigStore
from bot.services.queue_service import submit_record

# Conversation states
ODOMETER, DESCRIPTION, COST = range(10, 13)

_VEHICLE_OVERRIDE_RE = re.compile(r"--vehicle\s+([1-9]\d*)")


def _extract_vehicle_override(args: str) -> tuple[str, int | None]:
    """Extract --vehicle <id> and return remaining args plus vehicle ID."""
    match = _VEHICLE_OVERRIDE_RE.search(args)
    if match:
        vehicle_id = int(match.group(1))
        remaining = _VEHICLE_OVERRIDE_RE.sub("", args).strip()
        return remaining, vehicle_id
    return args, None


def _clear_service_context(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Remove temporary service conversation values."""
    clear_prompt(context)
    for key in ("service_vehicle_id", "service_odometer", "service_description"):
        context.user_data.pop(key, None)


async def _get_vehicle_id(
    user_id: int, config_store: ConfigStore, override_id: int | None
) -> int | None:
    """Resolve the vehicle ID from override or active vehicle config."""
    if override_id is not None:
        return override_id
    return await config_store.get_active_vehicle(user_id)


async def _submit_service_record(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    record: ServiceRecordModel,
    vehicle_id: int,
    lang: str,
) -> None:
    """Submit a validated service record or queue it when offline."""
    user_id = update.effective_user.id
    if await stage(update.message, context, record, user_id, vehicle_id, lang):
        return
    payload = ServiceRecordPayload.from_validated(record)

    try:
        saved = await submit_record(
            context.bot_data["lubelogger_client"],
            context.bot_data["queue_service"],
            user_id,
            vehicle_id,
            payload,
        )
    except LubeLoggerApiError:
        await update.message.reply_text(get_text("lubelogger_error", lang))
        return
    if saved:
        await update.message.reply_text(
            get_text_with_units(
                labels(context),
                "service_saved",
                lang,
                description=record.description,
                cost=record.cost,
                odometer=record.odometer,
            )
        )
    else:
        await update.message.reply_text(get_text("service_queued", lang))


async def begin_service(
    update: Update, context: ContextTypes.DEFAULT_TYPE, lang: str, vehicle_id: int
) -> int:
    context.user_data["service_vehicle_id"] = vehicle_id
    await mileage_prompt(
        update,
        context,
        lang,
        get_text_with_units(labels(context), "service_prompt_odometer", lang),
    )
    return ODOMETER


async def service_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /service with inline args or start the guided conversation."""
    config_store: ConfigStore = context.bot_data["config_store"]
    user_id = update.effective_user.id
    lang = await config_store.get_language(user_id)

    parts = (update.message.text or "").split(None, 1)
    raw_args = parts[1] if len(parts) > 1 else ""
    remaining_args, vehicle_override = _extract_vehicle_override(raw_args)
    vehicle_id = await _get_vehicle_id(user_id, config_store, vehicle_override)
    if not permitted(context, user_id, vehicle_id):
        await update.message.reply_text(get_text("no_vehicle", lang))
        return ConversationHandler.END

    if not remaining_args:
        return await begin_service(update, context, lang, vehicle_id)

    try:
        service_input = CommandParser.parse_service(remaining_args)
    except ParseError:
        await update.message.reply_text(get_text("usage_service", lang))
        return ConversationHandler.END

    try:
        record = ServiceRecordModel(
            odometer=service_input.odometer,
            description=service_input.description,
            cost=service_input.cost,
        )
    except ValidationError as exc:
        await update.message.reply_text(_validation_error_to_message(exc, lang))
        return ConversationHandler.END

    await _submit_service_record(update, context, record, vehicle_id, lang)
    return ConversationHandler.END


async def service_odometer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Conversation step: receive a positive integer odometer reading."""
    config_store: ConfigStore = context.bot_data["config_store"]
    user_id = update.effective_user.id
    lang = await config_store.get_language(user_id)

    try:
        value = float(CommandParser.normalize_decimal(mileage_input(update, context)))
        if not math.isfinite(value) or value <= 0 or not value.is_integer():
            raise ValueError
    except (ValueError, TypeError):
        await prompt(update, context, lang, get_text("invalid_odometer", lang))
        return ODOMETER

    context.user_data["service_odometer"] = str(int(value))
    await prompt(update, context, lang, get_text("service_prompt_description", lang))
    return DESCRIPTION


async def service_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Conversation step: receive service description."""
    config_store: ConfigStore = context.bot_data["config_store"]
    user_id = update.effective_user.id
    lang = await config_store.get_language(user_id)
    text = update.message.text.strip()

    if not text:
        await prompt(update, context, lang, get_text("invalid_description", lang))
        return DESCRIPTION

    context.user_data["service_description"] = text
    await prompt(
        update, context, lang, get_text_with_units(labels(context), "service_prompt_cost", lang)
    )
    return COST


async def service_cost(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Conversation step: receive cost and finalize the service record."""
    config_store: ConfigStore = context.bot_data["config_store"]
    user_id = update.effective_user.id
    lang = await config_store.get_language(user_id)

    try:
        cost_value = float(CommandParser.normalize_decimal(update.message.text.strip()))
        if not math.isfinite(cost_value) or cost_value < 0:
            raise ValueError
    except (ValueError, TypeError):
        await prompt(update, context, lang, get_text("invalid_cost", lang))
        return COST

    try:
        record = ServiceRecordModel(
            odometer=context.user_data["service_odometer"],
            description=context.user_data["service_description"],
            cost=cost_value,
        )
    except ValidationError as exc:
        await update.message.reply_text(_validation_error_to_message(exc, lang))
        _clear_service_context(context)
        return ConversationHandler.END

    vehicle_id: int = context.user_data["service_vehicle_id"]
    try:
        await _submit_service_record(update, context, record, vehicle_id, lang)
    finally:
        _clear_service_context(context)
    return ConversationHandler.END


async def service_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /cancel during service conversation flow."""
    config_store: ConfigStore = context.bot_data["config_store"]
    user_id = update.effective_user.id
    lang = await config_store.get_language(user_id)
    _clear_service_context(context)
    await update.message.reply_text(get_text("conversation_cancelled", lang))
    return ConversationHandler.END


def _validation_error_to_message(exc: ValidationError, lang: str) -> str:
    """Convert a Pydantic validation error to a localized user message."""
    for error in exc.errors():
        field = error["loc"][0] if error["loc"] else "unknown"
        if field == "odometer":
            return get_text("invalid_odometer", lang)
        if field == "cost":
            return get_text("invalid_cost", lang)
        if field == "description":
            return get_text("invalid_description", lang)
    return get_text("unexpected_error", lang)


def get_service_conversation_handler(
    auth_filter: filters.BaseFilter | None = None,
) -> ConversationHandler:
    """Create and return the ConversationHandler for /service."""
    return ConversationHandler(
        entry_points=[CommandHandler("service", service_command, filters=auth_filter)],
        states=service_states(),
        fallbacks=[CommandHandler("cancel", service_cancel)],
        allow_reentry=True,
    )


def service_states() -> dict[int, list[BaseHandler]]:
    return {
        ODOMETER: [MessageHandler(filters.TEXT & ~filters.COMMAND, service_odometer)],
        DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, service_description)],
        COST: [MessageHandler(filters.TEXT & ~filters.COMMAND, service_cost)],
    }
