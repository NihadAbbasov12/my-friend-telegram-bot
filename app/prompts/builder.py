"""Assemble the final message list sent to the LLM.

This is where *dynamic context injection* happens: the static persona is combined
with the current date, the user's name, any stored notes ("user state"), an
optional mode directive, and the recent conversation history.
"""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from ..llm.base import ChatMessage
from ..memory.models import StoredMessage
from .persona import CRISIS_DIRECTIVE, MODE_GUIDANCE, PERSONA


def _now_string(tz_name: str) -> str:
    try:
        tz = ZoneInfo(tz_name)
    except Exception:  # noqa: BLE001 - bad/unknown tz falls back to UTC
        tz = timezone.utc
    return datetime.now(tz).strftime("%A, %d %B %Y, %H:%M %Z")


def build_system_prompt(
    *,
    user_name: str,
    mode: str | None,
    timezone_name: str,
    notes: str | None = None,
    crisis: bool = False,
) -> str:
    parts: list[str] = [PERSONA]

    context_lines = [
        "CURRENT CONTEXT",
        f"- You are speaking with: {user_name}.",
        f"- Current local date & time: {_now_string(timezone_name)}.",
    ]
    if notes:
        context_lines.append(
            "- Things you remember about them (their own notes):\n" + notes.strip()
        )
    parts.append("\n".join(context_lines))

    if mode and mode in MODE_GUIDANCE:
        parts.append(MODE_GUIDANCE[mode])

    # Appended last so it carries the strongest weight in the prompt.
    if crisis:
        parts.append(CRISIS_DIRECTIVE)

    return "\n\n".join(parts)


def build_messages(
    *,
    history: list[StoredMessage],
    user_text: str,
    user_name: str,
    mode: str | None,
    timezone_name: str,
    notes: str | None = None,
    crisis: bool = False,
) -> list[ChatMessage]:
    """Return [system, ...history, current user message]."""
    system = build_system_prompt(
        user_name=user_name,
        mode=mode,
        timezone_name=timezone_name,
        notes=notes,
        crisis=crisis,
    )
    messages: list[ChatMessage] = [ChatMessage("system", system)]
    for item in history:
        if item.role in ("user", "assistant") and item.content:
            messages.append(ChatMessage(item.role, item.content))  # type: ignore[arg-type]
    messages.append(ChatMessage("user", user_text))
    return messages
