"""Command handlers: /start, /help, /plan, /reflect, /focus, /support, /note,
/forget, /id, /ping.

Handlers stay thin — they parse intent and delegate to ``process_turn`` /
``ConversationService``. Shared objects (``settings``, ``conversation``) are
dependency-injected by aiogram from the dispatcher's workflow data.
"""
from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message

from ..config import Settings
from ..services.conversation import ConversationService
from ..services.reply import send_reply
from .turn import process_turn

router = Router(name="commands")

_START_TEXT = (
    "Hey — I'm Friend. Think of me as a grounded, honest mate who's here to help "
    "you think, plan, and stay disciplined.\n\n"
    "Talk to me normally, or use a command:\n"
    "• /plan — plan your day\n"
    "• /reflect — think through your day or your head\n"
    "• /focus — get unstuck and productive\n"
    "• /support — when things feel heavy\n"
    "• /note — tell me something to remember about you\n"
    "• /help — full list"
)

_HELP_TEXT = (
    "Here's what I can do:\n\n"
    "• /plan [context] — build a realistic plan for your day\n"
    "• /reflect [thoughts] — reflect honestly on your day or a situation\n"
    "• /focus [problem] — diagnose what's blocking you and give a next step\n"
    "• /support [what's up] — support when you're stressed or low\n"
    "• /note <text> — save a fact about you I should remember\n"
    "• /forget — wipe my memory of this chat/topic\n"
    "• /id — show this chat & topic id (useful for setup)\n"
    "• /ping — check I'm alive\n\n"
    "In a group I reply when you @mention me, reply to my messages, start a "
    "message with a trigger word, or post in a topic I'm assigned to."
)


@router.message(CommandStart())
async def cmd_start(message: Message, settings: Settings) -> None:
    await send_reply(message, _START_TEXT, settings)


@router.message(Command("help"))
async def cmd_help(message: Message, settings: Settings) -> None:
    await send_reply(message, _HELP_TEXT, settings)


@router.message(Command("ping"))
async def cmd_ping(message: Message, settings: Settings) -> None:
    await send_reply(message, "Still here.", settings)


@router.message(Command("id"))
async def cmd_id(message: Message, settings: Settings) -> None:
    text = (
        f"chat_id: <code>{message.chat.id}</code>\n"
        f"thread_id: <code>{message.message_thread_id}</code>\n"
        f"is_topic_message: {bool(message.is_topic_message)}"
    )
    # parse_mode defaults to None app-wide, so send raw to avoid surprises.
    await message.bot.send_message(
        chat_id=message.chat.id,
        text=text.replace("<code>", "").replace("</code>", ""),
        message_thread_id=message.message_thread_id,
    )


@router.message(Command("plan"))
async def cmd_plan(
    message: Message,
    command: CommandObject,
    settings: Settings,
    conversation: ConversationService,
) -> None:
    text = (command.args or "").strip() or "Help me plan my day."
    await process_turn(
        message, text, mode="plan", conversation=conversation, settings=settings
    )


@router.message(Command("reflect"))
async def cmd_reflect(
    message: Message,
    command: CommandObject,
    settings: Settings,
    conversation: ConversationService,
) -> None:
    text = (command.args or "").strip() or "Help me reflect on my day."
    await process_turn(
        message, text, mode="reflect", conversation=conversation, settings=settings
    )


@router.message(Command("focus"))
async def cmd_focus(
    message: Message,
    command: CommandObject,
    settings: Settings,
    conversation: ConversationService,
) -> None:
    text = (command.args or "").strip() or "Help me focus and be productive."
    await process_turn(
        message, text, mode="focus", conversation=conversation, settings=settings
    )


@router.message(Command("support"))
async def cmd_support(
    message: Message,
    command: CommandObject,
    settings: Settings,
    conversation: ConversationService,
) -> None:
    text = (command.args or "").strip() or "I'm stressed and could use some support."
    await process_turn(
        message, text, mode="support", conversation=conversation, settings=settings
    )


@router.message(Command("note"))
async def cmd_note(
    message: Message,
    command: CommandObject,
    settings: Settings,
    conversation: ConversationService,
) -> None:
    note = (command.args or "").strip()
    if not note:
        await send_reply(
            message,
            "Tell me what to remember, e.g. /note I'm training for a marathon in May.",
            settings,
        )
        return
    if message.from_user is None:
        return
    await conversation.add_note(
        chat_id=message.chat.id, user_id=message.from_user.id, note=note
    )
    await send_reply(message, "Got it — I'll keep that in mind.", settings)


@router.message(Command("forget"))
async def cmd_forget(
    message: Message,
    settings: Settings,
    conversation: ConversationService,
) -> None:
    removed = await conversation.forget(
        chat_id=message.chat.id, thread_id=message.message_thread_id or 0
    )
    await send_reply(
        message,
        f"Done — cleared {removed} message(s) from my memory of this topic. "
        "Fresh start.",
        settings,
    )
