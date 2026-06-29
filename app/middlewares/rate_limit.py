"""Per-user rate limiting.

Registered as an *inner* middleware on the chat router, so it only runs for
messages that already passed ``ShouldRespond`` (i.e. ones we intend to answer).
Two limits are enforced per (chat, user):
  - a minimum gap between replies (anti-flood), and
  - a rolling max-per-minute cap.
When a limit is hit the update is dropped silently (returns ``None``), which is
the right behaviour for a group bot — better quiet than spammy.

State is in-memory (fine for a single-process personal bot). For a multi-process
deployment, back this with Redis.
"""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from ..config import Settings

log = logging.getLogger(__name__)

_Key = tuple[int, int]


class ThrottlingMiddleware(BaseMiddleware):
    def __init__(self) -> None:
        self._last: dict[_Key, float] = {}
        self._events: dict[_Key, deque[float]] = defaultdict(deque)

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        settings: Settings | None = data.get("settings")
        if not isinstance(event, Message) or event.from_user is None or settings is None:
            return await handler(event, data)

        key: _Key = (event.chat.id, event.from_user.id)
        now = time.monotonic()

        last = self._last.get(key, 0.0)
        if now - last < settings.min_seconds_between_replies:
            log.debug("throttled (min interval) for %s", key)
            return None

        window = self._events[key]
        while window and now - window[0] > 60.0:
            window.popleft()
        if len(window) >= settings.rate_limit_per_minute:
            log.info("rate limit reached for %s", key)
            return None

        self._last[key] = now
        window.append(now)
        return await handler(event, data)
