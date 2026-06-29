"""Google Gemini provider (via the official ``google-genai`` SDK).

Gemini's API — like Claude — keeps the system prompt out of the message list
(``system_instruction``) and uses the role name ``model`` for assistant turns,
so we adapt the provider-agnostic ``ChatMessage`` list accordingly.

Contents and config are passed as plain dicts; the SDK validates and converts
them, which keeps this provider resilient to minor ``types`` API changes between
``google-genai`` releases.
"""
from __future__ import annotations

import logging

from google import genai

from .base import ChatMessage, LLMError, LLMProvider, wrap_llm_error

log = logging.getLogger(__name__)


class GeminiProvider(LLMProvider):
    def __init__(self, *, api_key: str, model: str, timeout: float = 60.0) -> None:
        # http_options.timeout is expressed in milliseconds.
        self._client = genai.Client(
            api_key=api_key,
            http_options={"timeout": int(timeout * 1000)},
        )
        self._model = model

    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float,
        max_tokens: int,
    ) -> str:
        system = "\n\n".join(m.content for m in messages if m.role == "system").strip()

        contents: list[dict] = []
        for m in messages:
            if m.role == "system":
                continue
            role = "model" if m.role == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": m.content}]})

        # Gemini requires the conversation to start with a 'user' turn.
        while contents and contents[0]["role"] != "user":
            contents.pop(0)
        if not contents:
            contents = [{"role": "user", "parts": [{"text": "(no message)"}]}]

        config: dict = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if system:
            config["system_instruction"] = system

        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=contents,
                config=config,
            )
        except Exception as exc:  # noqa: BLE001 - normalise to LLMError
            log.warning("Gemini request failed: %s", exc)
            raise wrap_llm_error(exc) from exc

        text = self._extract_text(response)
        if not text:
            # Empty output usually means the response was blocked by a safety
            # filter, or a 'thinking' model spent the whole token budget on
            # reasoning. Surface it as a retryable LLMError.
            raise LLMError("Gemini returned no text (blocked or token limit reached)")
        return text

    @staticmethod
    def _extract_text(response) -> str:
        # Fast path: the SDK's convenience accessor.
        try:
            if response.text:
                return response.text.strip()
        except Exception:  # noqa: BLE001 - .text can raise on non-text/blocked replies
            pass
        # Fallback: walk candidate parts manually.
        chunks: list[str] = []
        try:
            for candidate in response.candidates or []:
                content = getattr(candidate, "content", None)
                for part in getattr(content, "parts", None) or []:
                    piece = getattr(part, "text", None)
                    if piece:
                        chunks.append(piece)
        except Exception:  # noqa: BLE001
            return ""
        return "".join(chunks).strip()

    async def aclose(self) -> None:
        # google-genai manages its own async transport; nothing to close here.
        return None
