"""Prompt construction: persona + dynamic context injection."""
from __future__ import annotations

from .builder import build_messages
from .persona import MODE_GUIDANCE, PERSONA

__all__ = ["build_messages", "MODE_GUIDANCE", "PERSONA"]
