"""Apply the chat policy before any command, conversation or callback handler."""

from __future__ import annotations

import re
from dataclasses import dataclass
from time import monotonic

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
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


@dataclass(frozen=True)
class GroupChoice:
    owner: int
    options: frozenset[str]
    expires: float


async def group_choice(
    update: Update, context: ContextTypes.DEFAULT_TYPE, text: str, keyboard: InlineKeyboardMarkup
) -> None:
    """Bind the offered actions to this chat and this exact bot message."""
    rows = [
        [
            InlineKeyboardButton(button.text, callback_data=f"group:{button.callback_data}")
            for button in row
        ]
        for row in keyboard.inline_keyboard
    ]
    message = await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(rows))
    pending: dict[int, GroupChoice] = context.chat_data.setdefault("group_choices", {})
    if len(pending) >= 32:
        pending.pop(next(iter(pending)))
    pending[message.message_id] = GroupChoice(
        update.effective_user.id,
        frozenset(button.callback_data for row in rows for button in row),
        monotonic() + 900,
    )


class GroupGuard:
    def __init__(self, config: BotConfig) -> None:
        self.users = frozenset(config.allowed_user_ids)
        self.chats = frozenset(config.allowed_chat_ids)
        self.mode = config.group_mode
        self.family = config.family_groups

    async def __call__(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user, chat = update.effective_user, update.effective_chat
        if not user or user.id not in self.users or not chat:
            raise ApplicationHandlerStop
        query = update.callback_query
        if chat.type == ChatType.PRIVATE:
            if query and isinstance(query.data, str) and query.data.startswith("group:"):
                await query.answer()
                raise ApplicationHandlerStop
            return
        if chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP) or self.mode == "disabled":
            raise ApplicationHandlerStop
        if self.chats and chat.id not in self.chats:
            raise ApplicationHandlerStop
        if self.family:
            group = self.family.get(chat.id)
            if group is None or user.id not in group.members:
                raise ApplicationHandlerStop
            if group.read_only and update.message:
                command = (update.message.text or "").partition("@")[0].split()
                if command and command[0].lower().lstrip("/") in _WRITE_COMMANDS:
                    raise ApplicationHandlerStop
        if query:
            pending: dict[int, GroupChoice] = context.chat_data.get("group_choices", {})
            message_id = query.message.message_id if query.message else None
            choice = pending.get(message_id)
            if (
                choice is None
                or choice.owner != user.id
                or choice.expires <= monotonic()
                or not isinstance(query.data, str)
                or query.data not in choice.options
            ):
                await query.answer()
                raise ApplicationHandlerStop
            del pending[message_id]
            return
        if not update.message or not group_command_allowed(
            update.message.text or "", context.bot.username, self.mode
        ):
            raise ApplicationHandlerStop
