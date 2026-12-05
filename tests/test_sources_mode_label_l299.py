"""Source text: the Sources heading is built in the browser from a fixed label
map, and no Python test renders it. L-chat-299: "What did I write this week?"
showed "Sources: 6 notes · window", the raw mode name, over notes a tool had
listed rather than the window search found."""

from __future__ import annotations

import re

from tests._app_js import app_js_text


def _labels() -> str:
    found = re.search(r"const SEARCH_MODE_LABELS = \{(.*?)\n\};", app_js_text(), re.S)
    assert found, "SEARCH_MODE_LABELS moved"
    return found.group(1)


def test_every_mode_the_chat_pool_sends_has_words():
    labels = _labels()
    for mode in ("hybrid", "semantic", "keyword", "recent", "dated", "none", "outside_range", "category", "window"):
        assert re.search(rf"\b{mode}: \"[a-z][^\"]+\"", labels), mode


def test_the_mode_is_said_only_over_sources_the_search_found():
    text = app_js_text()
    assert re.search(r"const how = mode && mode !== \"none\" && fromSearch \?", text)
    assert "searched.has(s.id)" in text
