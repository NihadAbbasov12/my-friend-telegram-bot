"""Conversation orchestration.

Ties together the three infrastructure pieces — memory, prompt building, and the
LLM provider — behind one method the handlers call. Handlers stay thin; all the
"what actually happens on a turn" logic lives here.
"""
from __future__ import annotations

import logging

from ..config import Settings
from ..llm.base import ChatMessage, LLMError, LLMProvider, LLMRateLimitError
from ..memory.store import MemoryStore
from ..prompts.builder import build_messages
from ..safety.crisis import detect_crisis

log = logging.getLogger(__name__)

_FALLBACK = (
    "I'm here, but I couldn't reach my brain just now (the AI service errored). "
    "Give me a moment and try again."
)

_RATE_LIMITED = (
    "I've hit the AI usage limit for now (the model's free-tier quota is used up). "
    "Give it a minute — or switch model / enable billing — and try again."
)

# Assistant turns are stored under this synthetic user id.
_ASSISTANT_ID = 0


class ConversationService:
    def __init__(
        self,
        *,
        llm: LLMProvider,
        memory: MemoryStore,
        settings: Settings,
    ) -> None:
        self._llm = llm
        self._memory = memory
        self._settings = settings

    @property
    def memory(self) -> MemoryStore:
        return self._memory

    async def handle(
        self,
        *,
        chat_id: int,
        thread_id: int,
        user_id: int,
        username: str,
        text: str,
        mode: str | None = None,
    ) -> str:
        """Run one conversational turn and return the reply text."""
        # Deterministic safety net: if the message contains high-risk language,
        # force support mode and inject extra safety guidance, independently of
        # whether the model would have recognised the crisis on its own.
        crisis = detect_crisis(text)
        if crisis and mode is None:
            mode = "support"

        history = await self._memory.get_recent(
            chat_id=chat_id,
            thread_id=thread_id,
            limit=self._settings.history_limit,
        )
        state = await self._memory.get_state(chat_id=chat_id, user_id=user_id)

        messages = build_messages(
            history=history,
            user_text=text,
            user_name=username,
            mode=mode,
            timezone_name=self._settings.timezone,
            notes=state.get("notes"),
            crisis=crisis,
        )

        reply = await self._complete_with_retry(messages)

        # Persist the turn atomically only after a reply was produced. If
        # persistence fails the user still gets their answer — we log and move on
        # rather than crashing the handler or leaving a half-written turn.
        try:
            await self._memory.add_turn(
                chat_id=chat_id,
                thread_id=thread_id,
                user_id=user_id,
                username=username,
                user_content=text,
                assistant_user_id=_ASSISTANT_ID,
                assistant_username="Friend",
                assistant_content=reply,
            )
        except Exception:
            log.exception("Failed to persist turn (reply was produced; continuing)")
        return reply

    async def add_note(self, *, chat_id: int, user_id: int, note: str) -> None:
        """Append a free-text note to the user's persistent state."""
        state = await self._memory.get_state(chat_id=chat_id, user_id=user_id)
        existing = state.get("notes", "")
        combined = (existing + f"\n- {note.strip()}").strip()
        await self._memory.set_state(
            chat_id=chat_id, user_id=user_id, key="notes", value=combined
        )

    async def forget(self, *, chat_id: int, thread_id: int) -> int:
        return await self._memory.clear(chat_id=chat_id, thread_id=thread_id)

    async def _complete_with_retry(
        self, messages: list[ChatMessage], attempts: int = 2
    ) -> str:
        for attempt in range(1, attempts + 1):
            try:
                reply = await self._llm.complete(
                    messages,
                    temperature=self._settings.llm_temperature,
                    max_tokens=self._settings.llm_max_tokens,
                )
                if reply:
                    return reply
                log.warning("LLM returned empty reply (attempt %s)", attempt)
            except LLMRateLimitError as exc:
                # Immediate retries are pointless under a rate/quota limit.
                log.warning("LLM rate-limited: %s", exc)
                return _RATE_LIMITED
            except LLMError as exc:
                log.warning("LLM error (attempt %s/%s): %s", attempt, attempts, exc)
        return _FALLBACK
