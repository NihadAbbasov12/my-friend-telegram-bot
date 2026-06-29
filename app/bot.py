"""Application wiring and lifecycle.

Builds the Bot + Dispatcher, constructs the infrastructure (memory, LLM provider,
conversation service), registers middlewares and routers, and runs long polling
with graceful startup/shutdown.
"""
from __future__ import annotations

import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import BotCommand

from .config import Settings, get_settings
from .handlers import chat, commands
from .llm import build_provider
from .llm.base import LLMProvider
from .logging_setup import setup_logging
from .memory import SQLiteMemoryStore
from .middlewares import LoggingMiddleware
from .services.conversation import ConversationService

log = logging.getLogger("friend")

_COMMANDS = [
    BotCommand(command="plan", description="Plan your day"),
    BotCommand(command="reflect", description="Reflect on your day or thoughts"),
    BotCommand(command="focus", description="Get unstuck and productive"),
    BotCommand(command="support", description="Support when you're stressed"),
    BotCommand(command="note", description="Tell me something to remember"),
    BotCommand(command="forget", description="Wipe my memory of this topic"),
    BotCommand(command="id", description="Show chat & topic id"),
    BotCommand(command="help", description="Show help"),
]


async def _set_commands(bot: Bot) -> None:
    try:
        await bot.set_my_commands(_COMMANDS)
    except Exception:  # noqa: BLE001 - non-fatal
        log.warning("Could not set bot commands", exc_info=True)


def build_dispatcher(
    settings: Settings,
    *,
    conversation: ConversationService,
) -> Dispatcher:
    dp = Dispatcher()

    # Shared objects injected into handlers/filters/middlewares by name.
    dp["settings"] = settings
    dp["conversation"] = conversation

    # Outer middleware: runs for EVERY message before filtering (so ignored
    # messages are logged too). `.middleware()` would be inner-only.
    dp.message.outer_middleware(LoggingMiddleware())

    # Order matters: commands first so "/plan ..." isn't caught by the chat router.
    dp.include_router(commands.router)
    dp.include_router(chat.router)
    return dp


async def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=None),
    )

    memory = SQLiteMemoryStore(settings.db_path)
    await memory.init()

    llm: LLMProvider = build_provider(settings)
    conversation = ConversationService(llm=llm, memory=memory, settings=settings)

    dp = build_dispatcher(settings, conversation=conversation)

    me = await bot.me()
    log.info("Starting @%s (id=%s) with provider=%s model=%s",
             me.username, me.id, settings.llm_provider, settings.llm_model)
    await _set_commands(bot)

    try:
        # Drop updates accumulated while the bot was offline.
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        log.info("Shutting down…")
        await llm.aclose()
        await memory.aclose()
        await bot.session.close()
