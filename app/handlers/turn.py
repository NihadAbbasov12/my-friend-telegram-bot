"""Shared 'run one turn' helper used by both command and chat handlers."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from aiogram.enums import ChatAction
from aiogram.types import Message

from ..services.reply import send_reply

if TYPE_CHECKING:  # avoid import cycles at runtime
    from ..config import Settings
    from ..services.conversation import ConversationService

log = logging.getLogger(__name__)


async def process_turn(
    message: Message,
    text: str,
    *,
    mode: str | None,
    conversation: "ConversationService",
    settings: "Settings",
) -> None:
    user = message.from_user
    if user is None:
        return

    thread_id = message.message_thread_id or 0

    # Show a "typing…" indicator while the LLM thinks (best-effort).
    try:
        await message.bot.send_chat_action(
            chat_id=message.chat.id,
            action=ChatAction.TYPING,
            message_thread_id=message.message_thread_id,
        )
    except Exception:  # noqa: BLE001 - never fail a turn over a typing indicator
        pass

    try:
        reply = await conversation.handle(
            chat_id=message.chat.id,
            thread_id=thread_id,
            user_id=user.id,
            username=user.full_name or (user.username or "friend"),
            text=text,
            mode=mode,
        )
    except Exception:  # noqa: BLE001 - last-resort guard, keep the bot alive
        log.exception("Unhandled error while processing turn")
        reply = "Something went wrong on my end. Try again in a moment."

    await send_reply(message, reply, settings)
