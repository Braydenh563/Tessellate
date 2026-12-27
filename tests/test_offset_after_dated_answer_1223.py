"""L-general-3060: "remind me a month before" reads the day the last answer named."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_carry
from tests._clock import pin_clock
from tests import _seed_follow_1222 as base
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize(("said", "asked"), [
    ("remind me a month before", "remind me on 3 December 2026 about mum's birthday"),
    ("remind me a week before that", "remind me on 27 December 2026 about mum's birthday"),
    ("remind me two days after", "remind me on 5 January 2027 about mum's birthday"),
])
def test_the_offset_is_taken_from_the_named_day(said, asked):
    assert composer_carry.offset_act(said, "2027-01-03", "when is mum's birthday?") == asked


def test_in_chat_the_reminder_card_has_the_day(client, session, monkeypatch):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    first = _chat(client, "when is Priya's birthday", [])
    frame = (first.get("frame") or [{}])[0].get("frame")
    history = [{"question": "when is Priya's birthday", "answer": first["text"], "frame": frame}]
    said = _chat(client, "remind me a month before", history)["text"]
    assert "4 May" in said and "When" not in said, (said, frame)


def test_a_does_question_is_said_back_as_a_fact():
    """The reminder was "My passport expire" (audit 1222)."""
    said = composer_carry.offset_act("remind me a month before", "2027-03-14", "when does my passport expire")
    assert said.endswith("about my passport expires"), said
