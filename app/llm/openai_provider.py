"""OpenAI-compatible provider.

Handles both OpenAI itself and any OpenAI-compatible gateway (OpenRouter, local
vLLM/Ollama, Azure-style proxies, ...) by varying ``base_url``.
"""
from __future__ import annotations

import logging

from openai import AsyncOpenAI

from .base import ChatMessage, LLMError, LLMProvider, wrap_llm_error

log = logging.getLogger(__name__)


class OpenAICompatibleProvider(LLMProvider):
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str | None = None,
        timeout: float = 60.0,
        default_headers: dict[str, str] | None = None,
    ) -> None:
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=2,
            default_headers=default_headers,
        )
        self._model = model

    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float,
        max_tokens: int,
    ) -> str:
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:  # noqa: BLE001 - normalise to LLMError
            log.warning("OpenAI-compatible request failed: %s", exc)
            raise wrap_llm_error(exc) from exc

        if not response.choices:
            raise LLMError("provider returned no choices")
        return (response.choices[0].message.content or "").strip()

    async def aclose(self) -> None:
        try:
            await self._client.close()
        except Exception:  # noqa: BLE001 - best-effort cleanup
            pass
