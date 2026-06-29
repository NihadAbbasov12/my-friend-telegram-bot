"""Tests for prompt assembly and dynamic context injection."""
from __future__ import annotations

from app.memory.models import StoredMessage
from app.prompts.builder import build_messages


def test_build_messages_structure():
    history = [
        StoredMessage(role="user", content="hi"),
        StoredMessage(role="assistant", content="hey"),
    ]
    messages = build_messages(
        history=history,
        user_text="what should I do today?",
        user_name="Aziz",
        mode="plan",
        timezone_name="UTC",
        notes="- training for a marathon",
    )

    assert messages[0].role == "system"
    # Persona + dynamic context are injected into the system prompt.
    assert "Aziz" in messages[0].content
    assert "marathon" in messages[0].content
    assert "PLAN THE DAY" in messages[0].content
    # History is preserved, oldest first, then the current user message.
    assert [m.role for m in messages[1:]] == ["user", "assistant", "user"]
    assert messages[-1].content == "what should I do today?"


def test_build_messages_without_mode_or_notes():
    messages = build_messages(
        history=[],
        user_text="hello",
        user_name="Aziz",
        mode=None,
        timezone_name="Europe/Tashkent",
        notes=None,
    )
    assert len(messages) == 2  # system + current user
    assert messages[0].role == "system"
    assert messages[1].content == "hello"
