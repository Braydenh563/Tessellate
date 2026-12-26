"""Source text: the two copy checks read sentences only a running browser
draws. A Help pointer is for a tool the words name (audit 1222 c1): "health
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


def test_search_and_index_does_not_call_a_missing_engine_in_use():
    """Audit 1222 b2: "not installed yet" and "bge-small, in use" at once."""
    from tests._app_js import app_js_text

    js = app_js_text()
    picker = js[js.index("function renderEmbeddingPicker("):][:2000]
    assert picker.index("builtin_embedding_installed === false") < picker.index(': "in use"')
    assert "not installed" in picker


def test_every_agent_mode_refusal_names_the_needle_package_too():
    """Audit 1222 a1: one truth about what Agent mode needs, wherever it is said."""
    import re

    from tests._app_js import app_js_text

    said = re.findall(r"Agent mode needs a model[^\"`]*", app_js_text())
    assert said and all("{name:pkgTools}" in line for line in said), said
