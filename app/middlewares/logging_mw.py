"""Outer middleware that logs incoming messages (registered on the dispatcher)."""
from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

log = logging.getLogger("friend.updates")


class LoggingMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and event.text:
            user = event.from_user
            log.debug(
                "msg chat=%s thread=%s user=%s: %.80s",
                event.chat.id,
                event.message_thread_id,
                user.id if user else None,
                event.text,
            )
        return await handler(event, data)
