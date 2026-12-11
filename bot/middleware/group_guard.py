"""Apply the chat policy before any command, conversation or callback handler."""

from __future__ import annotations

import re

from telegram import Update
from telegram.constants import ChatType
from telegram.ext import ApplicationHandlerStop, ContextTypes

from bot.config import BotConfig

_WRITE_COMMANDS = {"fuel", "service", "odo"}


def group_command_allowed(text: str, username: str, mode: str) -> bool:
    """Group writes must include data, even when a vehicle override is supplied."""
    parts = text.split(None, 1)
    if not parts or not parts[0].startswith("/"):
        return False
    command, separator, target = parts[0][1:].lower().partition("@")
    if separator:
        if not target or target != username.lower():
            return False
    elif mode != "commands":
        return False
    if command in _WRITE_COMMANDS:
        return len(parts) == 2 and bool(re.sub(r"--vehicle\s+[1-9]\d*", "", parts[1]).strip())
    return True


class GroupGuard:
    def __init__(self, config: BotConfig) -> None:
        self.users = frozenset(config.allowed_user_ids)
        self.chats = frozenset(config.allowed_chat_ids)
        self.mode = config.group_mode

    async def __call__(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user, chat = update.effective_user, update.effective_chat
        if not user or user.id not in self.users or not chat:
            raise ApplicationHandlerStop
        if chat.type == ChatType.PRIVATE:
            return
        if chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP) or self.mode == "disabled":
            raise ApplicationHandlerStop
        if self.chats and chat.id not in self.chats:
            raise ApplicationHandlerStop
        if update.callback_query:
            return
        if not update.message or not group_command_allowed(
            update.message.text or "", context.bot.username, self.mode
        ):
            raise ApplicationHandlerStop
