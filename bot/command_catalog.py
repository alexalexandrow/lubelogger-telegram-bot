"""Central catalog of user-facing Telegram commands."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from telegram import Bot, BotCommand
from telegram.error import TelegramError

from bot.i18n import get_text
from bot.languages import SUPPORTED_LANGUAGES


@dataclass(frozen=True, slots=True)
class CommandSpec:
    """Metadata used to render and optionally expose one Telegram command."""

    name: str
    description_key: str
    usage_key: str | None = None
    section_key: str = "help_section_general"
    show_in_help: bool = True


COMMAND_CATALOG: tuple[CommandSpec, ...] = (
    CommandSpec("start", "help_start"),
    CommandSpec("help", "help_help"),
    CommandSpec("source", "help_source"),
    CommandSpec("license", "help_license"),
    CommandSpec("lang", "help_lang"),
    CommandSpec("settings", "help_settings"),
    CommandSpec("cancel", "help_cancel"),
    CommandSpec("resume", "help_resume"),
    CommandSpec("vehicle", "help_vehicle", section_key="help_section_records"),
    CommandSpec(
        "fuel",
        "help_fuel",
        usage_key="help_usage_fuel",
        section_key="help_section_records",
    ),
    CommandSpec(
        "service",
        "help_service",
        usage_key="help_usage_service",
        section_key="help_section_records",
    ),
    CommandSpec(
        "odo",
        "help_odo",
        usage_key="help_usage_odo",
        section_key="help_section_records",
    ),
    CommandSpec(
        "last", "help_last", usage_key="help_usage_last", section_key="help_section_status"
    ),
    CommandSpec("history", "help_history", section_key="help_section_status"),
    CommandSpec("report", "help_report", section_key="help_section_status"),
    CommandSpec("export", "help_export", section_key="help_section_status"),
    CommandSpec("reminders", "help_reminders", section_key="help_section_status"),
    CommandSpec("status", "help_status", section_key="help_section_status"),
    CommandSpec("queue", "help_queue", section_key="help_section_status"),
)


async def register_commands(bot: Bot) -> None:
    """Publish registered translations with English as the default."""
    for lang in SUPPORTED_LANGUAGES:
        commands = [
            BotCommand(spec.name, get_text(spec.description_key, lang))
            for spec in COMMAND_CATALOG
            if spec.show_in_help
        ]
        try:
            await bot.set_my_commands(commands, language_code=None if lang == "en" else lang)
        except TelegramError:
            logging.getLogger(__name__).warning("Could not register Telegram commands for %s", lang)
