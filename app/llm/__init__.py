"""LLM integration layer.

A small provider abstraction so the bot can talk to OpenAI, Anthropic (Claude),
or OpenRouter without the rest of the code knowing which one is in use.
"""
from __future__ import annotations

from .base import ChatMessage, LLMError, LLMProvider
from .factory import build_provider

__all__ = ["ChatMessage", "LLMError", "LLMProvider", "build_provider"]
