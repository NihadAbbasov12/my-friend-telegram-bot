"""Tests for the deterministic crisis-detection safety net."""
from __future__ import annotations

from app.prompts.builder import build_system_prompt
from app.safety.crisis import detect_crisis


def test_detects_english_crisis_language():
    assert detect_crisis("honestly I want to die") is True
    assert detect_crisis("I've been thinking about suicide") is True
    assert detect_crisis("sometimes I want to hurt myself") is True


def test_detects_russian_crisis_language():
    assert detect_crisis("я не хочу жить") is True
    assert detect_crisis("думаю покончить с собой") is True


def test_ignores_ordinary_messages():
    assert detect_crisis("help me plan my day") is False
    assert detect_crisis("this deadline is killing me at work") is False
    assert detect_crisis("") is False


def test_crisis_directive_injected_into_system_prompt():
    normal = build_system_prompt(
        user_name="Aziz", mode=None, timezone_name="UTC", crisis=False
    )
    flagged = build_system_prompt(
        user_name="Aziz", mode="support", timezone_name="UTC", crisis=True
    )
    assert "POSSIBLE CRISIS DETECTED" not in normal
    assert "POSSIBLE CRISIS DETECTED" in flagged
