"""Provider-agnostic LLM interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

Role = Literal["system", "user", "assistant"]


@dataclass(slots=True)
class ChatMessage:
    """A single message in an LLM conversation."""

    role: Role
    content: str


class LLMError(Exception):
    """Raised when an LLM provider fails to produce a completion."""


class LLMRateLimitError(LLMError):
    """Raised when the provider rejects the request due to rate/quota limits
    (e.g. HTTP 429). Retrying immediately won't help, so callers should surface a
    'try again shortly' message instead of looping."""


_RATE_LIMIT_MARKERS = (
    "429",
    "resource_exhausted",
    "rate limit",
    "ratelimit",
    "too many requests",
    "quota",
)


def wrap_llm_error(exc: Exception) -> LLMError:
    """Classify a raw provider exception into LLMError / LLMRateLimitError."""
    text = str(exc).lower()
    if any(marker in text for marker in _RATE_LIMIT_MARKERS):
        return LLMRateLimitError(str(exc))
    return LLMError(str(exc))


class LLMProvider(ABC):
    """Abstract base every concrete provider implements.

    Keeping this surface tiny (one method) is what makes switching providers a
    one-line config change.
    """

    @abstractmethod
    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Return the assistant's reply text for the given message list."""

    async def aclose(self) -> None:  # pragma: no cover - trivial default
        """Release any underlying network resources. Override if needed."""
        return None
