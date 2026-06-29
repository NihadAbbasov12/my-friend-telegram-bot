"""Tests for the SQLite memory store and conversation orchestration.

Uses asyncio.run directly so no pytest-asyncio plugin is required.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.llm.base import ChatMessage, LLMProvider, LLMRateLimitError
from app.memory import SQLiteMemoryStore
from app.services.conversation import ConversationService


def test_memory_roundtrip(tmp_path):
    async def run():
        store = SQLiteMemoryStore(str(tmp_path / "mem.sqlite3"))
        await store.init()
        try:
            for i in range(3):
                await store.add_message(
                    chat_id=1, thread_id=7, user_id=10, username="Aziz",
                    role="user", content=f"msg{i}",
                )
            recent = await store.get_recent(chat_id=1, thread_id=7, limit=2)
            # oldest-first, limited to 2 -> msg1, msg2
            assert [m.content for m in recent] == ["msg1", "msg2"]

            # state
            await store.set_state(chat_id=1, user_id=10, key="notes", value="x")
            state = await store.get_state(chat_id=1, user_id=10)
            assert state["notes"] == "x"

            removed = await store.clear(chat_id=1, thread_id=7)
            assert removed == 3
            assert await store.get_recent(chat_id=1, thread_id=7, limit=5) == []
        finally:
            await store.aclose()

    asyncio.run(run())


def test_add_turn_is_atomic(tmp_path):
    async def run():
        store = SQLiteMemoryStore(str(tmp_path / "turn.sqlite3"))
        await store.init()
        try:
            await store.add_turn(
                chat_id=1, thread_id=0, user_id=10, username="Aziz",
                user_content="hi", assistant_user_id=0,
                assistant_username="Friend", assistant_content="hey",
            )
            recent = await store.get_recent(chat_id=1, thread_id=0, limit=10)
            assert [(m.role, m.content) for m in recent] == [
                ("user", "hi"),
                ("assistant", "hey"),
            ]
        finally:
            await store.aclose()

    asyncio.run(run())


class _FakeLLM(LLMProvider):
    def __init__(self) -> None:
        self.calls: list[list[ChatMessage]] = []

    async def complete(self, messages, *, temperature, max_tokens) -> str:
        self.calls.append(messages)
        return "canned reply"


class _RateLimitedLLM(LLMProvider):
    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, messages, *, temperature, max_tokens) -> str:
        self.calls += 1
        raise LLMRateLimitError("429 RESOURCE_EXHAUSTED")


def test_conversation_handles_rate_limit(tmp_path):
    async def run():
        store = SQLiteMemoryStore(str(tmp_path / "rl.sqlite3"))
        await store.init()
        llm = _RateLimitedLLM()
        settings = SimpleNamespace(
            history_limit=10, timezone="UTC", llm_temperature=0.7, llm_max_tokens=100
        )
        service = ConversationService(llm=llm, memory=store, settings=settings)
        try:
            reply = await service.handle(
                chat_id=1, thread_id=0, user_id=10, username="Aziz",
                text="hi", mode=None,
            )
            # User gets a clear rate-limit message, not the generic fallback...
            assert "limit" in reply.lower()
            # ...and we don't waste a second immediate attempt on a 429.
            assert llm.calls == 1
        finally:
            await store.aclose()

    asyncio.run(run())


def test_conversation_persists_turn(tmp_path):
    async def run():
        store = SQLiteMemoryStore(str(tmp_path / "conv.sqlite3"))
        await store.init()
        llm = _FakeLLM()
        settings = SimpleNamespace(
            history_limit=10,
            timezone="UTC",
            llm_temperature=0.7,
            llm_max_tokens=100,
        )
        service = ConversationService(llm=llm, memory=store, settings=settings)
        try:
            reply = await service.handle(
                chat_id=1, thread_id=0, user_id=10, username="Aziz",
                text="hello", mode=None,
            )
            assert reply == "canned reply"
            # both the user message and the assistant reply are stored
            recent = await store.get_recent(chat_id=1, thread_id=0, limit=10)
            assert [m.role for m in recent] == ["user", "assistant"]
            assert recent[1].content == "canned reply"
        finally:
            await store.aclose()

    asyncio.run(run())
