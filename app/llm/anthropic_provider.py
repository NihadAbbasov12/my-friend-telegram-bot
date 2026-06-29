"""Anthropic (Claude) provider.

Claude's Messages API keeps the system prompt out of the message list and
requires the conversation to start with a ``user`` turn, so we adapt the
provider-agnostic ``ChatMessage`` list accordingly.
"""
from __future__ import annotations

import logging

from anthropic import AsyncAnthropic

from .base import ChatMessage, LLMError, LLMProvider, wrap_llm_error

log = logging.getLogger(__name__)


class AnthropicProvider(LLMProvider):
    def __init__(self, *, api_key: str, model: str, timeout: float = 60.0) -> None:
        self._client = AsyncAnthropic(api_key=api_key, timeout=timeout, max_retries=2)
        self._model = model

    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float,
        max_tokens: int,
    ) -> str:
        system = "\n\n".join(m.content for m in messages if m.role == "system").strip()

        convo: list[dict[str, str]] = [
            {"role": m.role, "content": m.content}
            for m in messages
            if m.role != "system"
        ]
        # Claude requires the first turn to be 'user'.
        while convo and convo[0]["role"] != "user":
            convo.pop(0)
        if not convo:
            convo = [{"role": "user", "content": "(no message)"}]

        kwargs: dict = {
            "model": self._model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": convo,
        }
        if system:
            kwargs["system"] = system

        try:
            response = await self._client.messages.create(**kwargs)
        except Exception as exc:  # noqa: BLE001 - normalise to LLMError
            log.warning("Anthropic request failed: %s", exc)
            raise wrap_llm_error(exc) from exc

        text = "".join(
            block.text
            for block in response.content
            if getattr(block, "type", None) == "text"
        ).strip()
        if not text:
            raise LLMError("Anthropic returned no text content")
        return text

    async def aclose(self) -> None:
        try:
            await self._client.close()
        except Exception:  # noqa: BLE001 - best-effort cleanup
            pass
