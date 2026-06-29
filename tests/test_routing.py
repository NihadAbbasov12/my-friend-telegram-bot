"""Unit tests for the pure 'should the bot respond' decision logic."""
from __future__ import annotations

from app.handlers.routing import should_engage

ALLOWED = {42}


def _engage(**overrides):
    base = dict(
        chat_type="supergroup",
        is_topic_message=False,
        thread_id=None,
        mentioned=False,
        replied_to_bot=False,
        triggered=False,
        allowed_topic_ids=ALLOWED,
    )
    base.update(overrides)
    return should_engage(**base)


def test_private_chat_always_engages():
    assert _engage(chat_type="private") is True


def test_group_silent_without_signal():
    assert _engage() is False


def test_group_engages_on_mention():
    assert _engage(mentioned=True) is True


def test_group_engages_on_reply_to_bot():
    assert _engage(replied_to_bot=True) is True


def test_group_engages_on_trigger_word():
    assert _engage(triggered=True) is True


def test_group_engages_in_allowed_topic():
    assert _engage(is_topic_message=True, thread_id=42) is True


def test_group_silent_in_other_topic():
    assert _engage(is_topic_message=True, thread_id=99) is False
