"""Data types used by the memory layer."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class StoredMessage:
    role: str  # "user" | "assistant"
    content: str
    username: str | None = None
    user_id: int = 0
    created_at: str | None = None
