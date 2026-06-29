"""Decide when the bot should respond in a group.

The pure decision logic lives in ``should_engage`` (easy to unit-test). The
``ShouldRespond`` aiogram filter wraps it: it computes mention/reply context from
the live ``Message``, then returns a small dict that is injected into the handler
(cleaned text + optional mode).
"""
from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.enums import ChatType
from aiogram.filters import BaseFilter
from aiogram.types import Message, User

from ..config import Settings

log = logging.getLogger(__name__)


def should_engage(
    *,
    chat_type: str,
    is_topic_message: bool,
    thread_id: int | None,
    mentioned: bool,
    replied_to_bot: bool,
    triggered: bool,
    allowed_topic_ids: set[int],
) -> bool:
    """Pure predicate: should the bot reply to this (already text) message?

    Private chats: always. Groups: only on an explicit signal — a mention, a
    reply to the bot, a trigger word, or being inside an allow-listed topic.
    """
    if chat_type == ChatType.PRIVATE:
        return True
    if mentioned or replied_to_bot or triggered:
        return True
    if is_topic_message and thread_id is not None and thread_id in allowed_topic_ids:
        return True
    return False


def is_mentioned(message: Message, me: User) -> bool:
    text = message.text or ""
    username = (me.username or "").lower()
    for entity in message.entities or []:
        if entity.type == "mention" and username:
            segment = text[entity.offset : entity.offset + entity.length]
            if segment.lower() == f"@{username}":
                return True
        elif entity.type == "text_mention" and entity.user and entity.user.id == me.id:
            return True
    return False


def clean_text(text: str, me: User, triggers: list[str]) -> str:
    """Strip the bot's @mention and any leading trigger word from the text."""
    cleaned = text
    if me.username:
        cleaned = cleaned.replace(f"@{me.username}", " ")
    cleaned = " ".join(cleaned.split()).strip()
    for word in triggers:
        if cleaned.lower().startswith(word.lower()):
            cleaned = cleaned[len(word) :].lstrip(" ,:;-—").strip()
            break
    return cleaned or text.strip()


class ShouldRespond(BaseFilter):
    """Filter for free-text (non-command) messages.

    Returns ``False`` to ignore, or a dict ``{cleaned_text, mode}`` to handle.
    ``settings`` and ``bot`` are dependency-injected by aiogram.
    """

    async def __call__(  # type: ignore[override]
        self, message: Message, bot: Bot, settings: Settings
    ) -> bool | dict[str, object]:
        user = message.from_user
        if user is None or user.is_bot:
            return False

        text = message.text or ""
        if not text.strip() or text.startswith("/"):
            return False

        if settings.allowed_chat_ids and message.chat.id not in settings.allowed_chat_ids:
            log.debug(
                "ignored: chat %s not in ALLOWED_CHAT_IDS=%s",
                message.chat.id,
                settings.allowed_chat_ids,
            )
            return False

        if message.chat.type == ChatType.PRIVATE:
            return {"cleaned_text": text.strip(), "mode": None}

        me = await bot.me()  # cached after first call
        mentioned = is_mentioned(message, me)
        replied_to_bot = bool(
            settings.respond_to_replies
            and message.reply_to_message
            and message.reply_to_message.from_user
            and message.reply_to_message.from_user.id == me.id
        )
        triggered = any(
            text.lower().startswith(word.lower()) for word in settings.trigger_words
        )

        if not should_engage(
            chat_type=message.chat.type,
            is_topic_message=bool(message.is_topic_message),
            thread_id=message.message_thread_id,
            mentioned=mentioned,
            replied_to_bot=replied_to_bot,
            triggered=triggered,
            allowed_topic_ids=settings.allowed_topic_ids,
        ):
            log.debug(
                "ignored group msg in chat=%s thread=%s "
                "(mentioned=%s replied_to_bot=%s triggered=%s allowed_topics=%s). "
                "Need an @mention, a reply to the bot, a trigger word "
                "(%s), or this thread in ALLOWED_TOPIC_IDS.",
                message.chat.id,
                message.message_thread_id,
                mentioned,
                replied_to_bot,
                triggered,
                settings.allowed_topic_ids,
                settings.trigger_words,
            )
            return False

        return {
            "cleaned_text": clean_text(text, me, settings.trigger_words),
            "mode": None,
        }
