"""Safe outbound messaging helpers.

Centralises two concerns:
- Splitting replies so they never exceed Telegram's 4096-char hard limit.
- Always posting back into the correct forum *topic* (message_thread_id).
"""
from __future__ import annotations

import logging

from aiogram.types import Message

from ..config import Settings

log = logging.getLogger(__name__)

_TELEGRAM_HARD_LIMIT = 4096


def split_text(text: str, limit: int) -> list[str]:
    """Split ``text`` into chunks <= ``limit`` chars, preferring paragraph and
    line boundaries before falling back to a hard character cut."""
    limit = max(1, min(limit, _TELEGRAM_HARD_LIMIT))
    text = text.strip()
    if len(text) <= limit:
        return [text] if text else []

    chunks: list[str] = []
    remaining = text
    while len(remaining) > limit:
        window = remaining[:limit]
        # Prefer to break at a paragraph, then a newline, then a space.
        split_at = window.rfind("\n\n")
        if split_at < limit // 2:
            split_at = window.rfind("\n")
        if split_at < limit // 2:
            split_at = window.rfind(" ")
        if split_at <= 0:
            split_at = limit
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    if remaining:
        chunks.append(remaining)
    return [c for c in chunks if c]


async def send_reply(message: Message, text: str, settings: Settings) -> None:
    """Send ``text`` back into the same chat and topic as ``message``."""
    if not text.strip():
        text = "…"
    thread_id = message.message_thread_id  # None outside of forum topics
    for chunk in split_text(text, settings.max_reply_chars):
        await message.bot.send_message(
            chat_id=message.chat.id,
            text=chunk,
            message_thread_id=thread_id,
        )
