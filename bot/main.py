"""Main entry point — load config, initialize services, start polling."""

from __future__ import annotations

import logging
import sys

from telegram import Bot, Update
from telegram.error import InvalidToken, TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    TypeHandler,
    filters,
)

from bot.command_catalog import register_commands
from bot.config import BotConfig, load_config
from bot.exceptions import ConfigurationError
from bot.handlers.export import export_command
from bot.handlers.help import distribution_command, help_command
from bot.handlers.history import history_command
from bot.handlers.menu import menu_callback
from bot.handlers.personal import PersonalApplication, load_personal
from bot.handlers.preferences import settings_command
from bot.handlers.query import last_command, queue_command, status_command
from bot.handlers.records import cancel_record, guard_prompt, records
from bot.handlers.reminders import reminders_command
from bot.handlers.report import report_command
from bot.handlers.review import edit_text, invalidate, review_action
from bot.handlers.settings import get_settings_handlers
from bot.handlers.vehicle import get_vehicle_handlers
from bot.health import PollingBot
from bot.i18n import get_text
from bot.middleware.auth import create_auth_filter
from bot.middleware.group_guard import GroupGuard
from bot.models.responses import QueueItem
from bot.models.validators import set_record_timezone
from bot.services.config_store import ConfigStore
from bot.services.database import init_db
from bot.services.lubelogger_client import LubeLoggerClient
from bot.services.notifications import Subscriptions, notify
from bot.services.queue_service import QueueService
from bot.units import DISPLAY_UNITS_KEY

logger = logging.getLogger(__name__)


def _group_by_user(items: list[QueueItem]) -> dict[int, int]:
    """Count queue items per submitting user ID."""
    counts: dict[int, int] = {}
    for item in items:
        counts[item.user_id] = counts.get(item.user_id, 0) + 1
    return counts


async def _notify_users(
    bot: Bot,
    config_store: ConfigStore,
    items: list[QueueItem],
    single_key: str,
    multi_key: str,
) -> None:
    """Send one localized summary message per user for queue outcomes."""
    for user_id, count in _group_by_user(items).items():
        lang = await config_store.get_language(user_id)
        text = get_text(single_key, lang) if count == 1 else get_text(multi_key, lang, count=count)
        try:
            await bot.send_message(chat_id=user_id, text=text)
        except TelegramError as exc:
            logger.warning("Could not notify user %d about queue outcome: %s", user_id, exc)


async def retry_queue_job(context: object) -> None:
    """Job queue callback: flush pending records periodically, then notify users."""
    from telegram.ext import CallbackContext

    ctx: CallbackContext = context  # type: ignore[assignment]
    queue_service: QueueService = ctx.bot_data["queue_service"]
    client: LubeLoggerClient = ctx.bot_data["lubelogger_client"]
    config_store: ConfigStore = ctx.bot_data["config_store"]
    result = await queue_service.flush(client)
    if result.sent > 0 or result.failed > 0:
        logger.info(
            "Queue flush: sent=%d, failed=%d, remaining=%d",
            result.sent,
            result.failed,
            result.remaining,
        )

    if result.sent_items:
        await _notify_users(
            ctx.bot, config_store, result.sent_items, "queue_synced", "queue_synced_multi"
        )
    if result.failed_items:
        await _notify_users(
            ctx.bot, config_store, result.failed_items, "queue_failed", "queue_failed_multi"
        )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log unexpected update errors and return a safe user-facing message."""
    error = context.error
    if error is None:
        logger.error("Unhandled Telegram update error without exception details")
    else:
        logger.error("Unhandled Telegram update error", exc_info=error)

    message = getattr(update, "effective_message", None)
    if message is None:
        return

    try:
        await message.reply_text(get_text("unexpected_error", "en"))
    except TelegramError as exc:
        logger.warning("Could not send unexpected-error message: %s", exc)


class _SecretFormatter(logging.Formatter):
    """Redact credentials after formatting, including third-party tracebacks."""

    def __init__(self, *secrets: str) -> None:
        super().__init__("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        self.secrets = sorted(filter(None, secrets), key=len, reverse=True)

    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        for secret in self.secrets:
            message = message.replace(secret, "[REDACTED]")
        return message


def register_handlers(app: Application, config: BotConfig) -> None:
    app.bot_data["vehicle_access"] = config.vehicle_access
    auth = create_auth_filter(config.allowed_user_ids)
    app.add_handler(TypeHandler(Update, GroupGuard(config)), group=-100)
    app.add_handler(TypeHandler(Update, load_personal), group=-90)
    app.add_handler(CallbackQueryHandler(guard_prompt, pattern=r"^fuel_"), group=-2)
    app.add_handler(TypeHandler(Update, invalidate), group=-4)
    app.add_handler(
        CallbackQueryHandler(review_action, pattern=r"^review:[^:]+:(save|cancel|edit:[a-z_]+)$")
    )
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, edit_text))
    app.add_handler(records(auth), group=-1)
    app.add_handler(CommandHandler("cancel", cancel_record, filters=auth))
    app.add_handler(CallbackQueryHandler(menu_callback, pattern=r"^menu:"))
    app.add_handler(
        CommandHandler("settings", settings_command, filters=auth & filters.ChatType.PRIVATE)
    )
    app.add_handler(
        CommandHandler("history", history_command, filters=auth & filters.ChatType.PRIVATE)
    )
    app.add_handler(
        CommandHandler("report", report_command, filters=auth & filters.ChatType.PRIVATE)
    )
    app.add_handler(
        CommandHandler("export", export_command, filters=auth & filters.ChatType.PRIVATE)
    )
    app.add_handler(
        CommandHandler("reminders", reminders_command, filters=auth & filters.ChatType.PRIVATE)
    )
    app.add_handler(CommandHandler("help", help_command, filters=auth))
    app.add_handler(CommandHandler(["license", "source"], distribution_command, filters=auth))

    vehicle_cmd, vehicle_cb = get_vehicle_handlers(auth_filter=auth)
    app.add_handler(vehicle_cmd)
    app.add_handler(vehicle_cb)

    start_handler, lang_handler, lang_cb = get_settings_handlers(auth_filter=auth)
    app.add_handler(start_handler)
    app.add_handler(lang_handler)
    app.add_handler(lang_cb)

    app.add_handler(CommandHandler("last", last_command, filters=auth))
    app.add_handler(CommandHandler("status", status_command, filters=auth))
    app.add_handler(CommandHandler("queue", queue_command, filters=auth))


def main() -> None:
    """Entry point — load config, initialize services, start polling."""
    try:
        config = load_config()
    except ConfigurationError as exc:
        logger.error("Configuration error: %s", exc)
        sys.exit(1)

    token = config.telegram_bot_token.get_secret_value()
    handler = logging.StreamHandler()
    handler.setFormatter(
        _SecretFormatter(
            token,
            config.lubelogger_api_key.get_secret_value(),
            config.lubelogger_password.get_secret_value(),
        )
    )
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    # Telegram includes the bot token in every request URL.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logger.info("Starting bot: allowed users=%d", len(config.allowed_user_ids))

    set_record_timezone(config.tz)
    app = (
        Application.builder().application_class(PersonalApplication).bot(PollingBot(token)).build()
    )

    async def cleanup(context: ContextTypes.DEFAULT_TYPE) -> None:
        queue: QueueService = context.bot_data["queue_service"]
        await queue.prune_sent(config.sent_retention_days)

    async def post_init(application: Application) -> None:  # type: ignore[type-arg]
        await init_db(config.db_path)
        client = LubeLoggerClient(
            config.lubelogger_url,
            config.lubelogger_api_key.get_secret_value(),
            config.http_timeout,
            username=config.lubelogger_username,
            password=config.lubelogger_password.get_secret_value(),
        )
        queue_service = QueueService(
            config.db_path,
            config.max_retry_attempts,
            allowed_users=config.allowed_user_ids,
            vehicle_access=config.vehicle_access,
        )
        config_store = ConfigStore(config.db_path)

        application.bot_data["lubelogger_client"] = client
        application.bot_data["queue_service"] = queue_service
        application.bot_data["config_store"] = config_store
        application.bot_data["subscriptions"] = Subscriptions(config.db_path)
        application.bot_data["default_zone"] = config.tz
        application.bot_data["allowed_user_ids"] = config.allowed_user_ids
        application.bot_data[DISPLAY_UNITS_KEY] = config.display_units

        if application.job_queue is not None:
            application.job_queue.run_repeating(notify, interval=900, first=90)
            if config.sent_retention_days:
                application.job_queue.run_repeating(cleanup, interval=86400, first=60)
            application.job_queue.run_repeating(
                retry_queue_job,
                interval=config.queue_retry_interval,
                first=config.queue_retry_interval,
            )

        await register_commands(application.bot)

    async def post_shutdown(application: Application) -> None:  # type: ignore[type-arg]
        client: LubeLoggerClient | None = application.bot_data.get("lubelogger_client")
        if client is not None:
            await client.close()

    app.post_init = post_init
    app.post_shutdown = post_shutdown
    app.add_error_handler(error_handler)

    register_handlers(app, config)

    try:
        app.run_polling()
    except InvalidToken:
        logger.error("Telegram rejected TELEGRAM_BOT_TOKEN")
        sys.exit(1)


if __name__ == "__main__":
    main()
