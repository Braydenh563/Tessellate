"""A Help pointer is for a tool the words name (audit 1222 c1): "health
notes", "plant watering" and "quotes" are asks of the notes, and each was
offered "a tool for that too" from a topic that only used the word."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_help

ANSWER = {"shape": "overview", "parts": [("note", "Water the fern weekly")], "text": "Water the fern weekly"}


@pytest.mark.parametrize("question", ["health notes", "plant watering", "quotes"])
def test_a_plain_notes_ask_gets_no_tool_offer(question):
    assert composer_help.offered(dict(ANSWER), question)["text"] == ANSWER["text"]
    assert composer_help._feature_instead(question, []) is None  # noqa: SLF001


@pytest.mark.parametrize("question", ["timer", "phone", "notes", "calculator"])
def test_a_named_tool_is_still_offered(question):
    assert "tool for that too" in composer_help.offered(dict(ANSWER), question)["text"]
