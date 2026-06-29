"""Lightweight crisis-language detection.

This is a *best-effort* deterministic safety net, not a clinical tool. It catches
a small set of explicit high-risk phrases (English + Russian) so the bot can
escalate to support mode and inject stronger safety guidance even if the model
would have missed the signal. The persona remains the primary handler; this only
raises the floor.

It is intentionally conservative (explicit phrases, not fuzzy sentiment) to keep
false positives low. Extend ``_PHRASES`` for your own language/community.
"""
from __future__ import annotations

# Substring matching on a lowercased message. Kept simple and predictable across
# languages rather than relying on word-boundary regex.
_PHRASES: tuple[str, ...] = (
    # English
    "kill myself",
    "killing myself",
    "end my life",
    "end it all",
    "want to die",
    "wanna die",
    "i'm suicidal",
    "im suicidal",
    "suicidal",
    "suicide",
    "self-harm",
    "self harm",
    "hurt myself",
    "cut myself",
    "better off dead",
    "no reason to live",
    "don't want to live",
    "dont want to live",
    "can't go on",
    "cant go on",
    # Russian
    "покончить с собой",
    "не хочу жить",
    "не хочу больше жить",
    "хочу умереть",
    "хочу сдохнуть",
    "свести счёты с жизнью",
    "счеты с жизнью",
    "суицид",
    "убить себя",
    "нет смысла жить",
    "причинить себе вред",
    "не вижу смысла жить",
)


def detect_crisis(text: str) -> bool:
    """Return True if the text contains explicit crisis/self-harm language."""
    if not text:
        return False
    lowered = text.lower()
    return any(phrase in lowered for phrase in _PHRASES)
