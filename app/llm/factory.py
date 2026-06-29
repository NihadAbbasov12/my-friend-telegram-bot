"""Construct the configured LLM provider from Settings."""
from __future__ import annotations

from ..config import Settings
from .anthropic_provider import AnthropicProvider
from .base import LLMProvider
from .gemini_provider import GeminiProvider
from .openai_provider import OpenAICompatibleProvider


def build_provider(settings: Settings) -> LLMProvider:
    """Return a ready-to-use provider based on ``settings.llm_provider``.

    Switching providers is a single env var change (``LLM_PROVIDER``); this is
    the only place that knows about concrete provider classes.
    """
    provider = settings.llm_provider

    if provider == "openai":
        if not settings.openai_api_key:
            raise RuntimeError("LLM_PROVIDER=openai but OPENAI_API_KEY is not set")
        return OpenAICompatibleProvider(
            api_key=settings.openai_api_key,
            model=settings.llm_model,
            base_url=settings.openai_base_url,
            timeout=settings.llm_timeout,
        )

    if provider == "openrouter":
        if not settings.openrouter_api_key:
            raise RuntimeError(
                "LLM_PROVIDER=openrouter but OPENROUTER_API_KEY is not set"
            )
        return OpenAICompatibleProvider(
            api_key=settings.openrouter_api_key,
            model=settings.llm_model,
            base_url=settings.openrouter_base_url,
            timeout=settings.llm_timeout,
            # Optional attribution headers recommended by OpenRouter.
            default_headers={
                "HTTP-Referer": "https://github.com/yourname/friend-bot",
                "X-Title": "Friend Bot",
            },
        )

    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise RuntimeError(
                "LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set"
            )
        return AnthropicProvider(
            api_key=settings.anthropic_api_key,
            model=settings.llm_model,
            timeout=settings.llm_timeout,
        )

    if provider == "gemini":
        if not settings.gemini_api_key:
            raise RuntimeError("LLM_PROVIDER=gemini but GEMINI_API_KEY is not set")
        return GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.llm_model,
            timeout=settings.llm_timeout,
        )

    raise RuntimeError(f"Unknown LLM_PROVIDER: {provider!r}")
