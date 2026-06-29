"""Free-text conversation handler.

Only fires when ``ShouldRespond`` decides the bot should engage. The throttling
middleware is attached as an *inner* middleware here, so rate limiting applies
only to messages we would actually answer — not to every message in the group.
"""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message

from ..config import Settings
from ..middlewares.rate_limit import ThrottlingMiddleware
from ..services.conversation import ConversationService
from .routing import ShouldRespond
from .turn import process_turn

router = Router(name="chat")
router.message.middleware(ThrottlingMiddleware())


@router.message(F.text, ShouldRespond())
async def on_message(
    message: Message,
    settings: Settings,
    conversation: ConversationService,
    cleaned_text: str,
    mode: str | None = None,
) -> None:
    await process_turn(
        message, cleaned_text, mode=mode, conversation=conversation, settings=settings
    )
