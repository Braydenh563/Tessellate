"""A second question that leaves its verb out is asked with the first one's (the agent's jobs, 2026-12-26)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tessellate.ai import shared_verb
from tessellate.api import chat_service_parts


@pytest.mark.parametrize(("before", "part", "asked"), [
    ("What time do I start on Snowdon", "what time on Scafell Pike?", "What time do I start on Scafell Pike?"),
    ("how much did I spend on food", "how much on petrol", "how much did I spend on petrol"),
    ("how many notes do I have in Work", "how many in Home", "how many notes do I have in Home"),
    ("when am I in Leeds", "when is the party", "when is the party"),
    ("what time do I start on Snowdon", "what about Scafell Pike", "what about Scafell Pike"),
    ("where did I park at the station", "how much at the station", "how much at the station"),
    ("what time do I start on Snowdon", "what time on Monday is the train", "what time on Monday is the train"),
    ("what time do I start on Snowdon", "what time in Leeds is the train", "what time in Leeds is the train"),
])
def test_the_verb_is_carried_only_when_it_was_left_out(before, part, asked):
    assert shared_verb.completed(before, part) == asked


def test_the_part_is_shown_as_said_and_asked_in_full(app_state):
    asked = "What time do I start on Snowdon and what time on Scafell Pike?"
    req = SimpleNamespace(question=asked, skill=None, history=[], body=SimpleNamespace(peek=False, composer_only=True))
    (_said, _first), (said, full) = chat_service_parts.parts(req)
    assert said.lower().startswith("what time on scafell") and "do I start on Scafell Pike" in full
