"""Abstract memory interface.

The bot only ever depends on this interface, so the SQLite implementation can be
swapped for Postgres or a vector store later without touching handlers/services.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from .models import StoredMessage


class MemoryStore(ABC):
    @abstractmethod
    async def init(self) -> None:
        """Create tables / open connections."""

    @abstractmethod
    async def add_message(
        self,
        *,
        chat_id: int,
        thread_id: int,
        user_id: int,
        username: str | None,
        role: str,
        content: str,
    ) -> None:
        """Persist one message turn."""

    @abstractmethod
    async def add_turn(
        self,
        *,
        chat_id: int,
        thread_id: int,
        user_id: int,
        username: str | None,
        user_content: str,
        assistant_user_id: int,
        assistant_username: str | None,
        assistant_content: str,
    ) -> None:
        """Persist a user message and the assistant reply *atomically*.

        Either both rows are committed or neither is, so history can never end up
        with a user message lacking its reply (or vice versa).
        """

    @abstractmethod
    async def get_recent(
        self, *, chat_id: int, thread_id: int, limit: int
    ) -> list[StoredMessage]:
        """Return the last ``limit`` messages for a chat+topic, oldest first."""

    @abstractmethod
    async def clear(self, *, chat_id: int, thread_id: int) -> int:
        """Delete stored messages for a chat+topic. Returns rows removed."""

    @abstractmethod
    async def get_state(self, *, chat_id: int, user_id: int) -> dict[str, str]:
        """Return the key/value state bag for a user in a chat."""

    @abstractmethod
    async def set_state(
        self, *, chat_id: int, user_id: int, key: str, value: str
    ) -> None:
        """Upsert one state key for a user."""

    @abstractmethod
    async def aclose(self) -> None:
        """Close connections."""
