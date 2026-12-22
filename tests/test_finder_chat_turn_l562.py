"""Source text: opening a chat at a turn is search.js behaviour in a browser, which pytest cannot run.

L562: a chat hit in Find anything opens the chat at the turn that holds the words.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _search_js() -> str:
    return (ROOT / "frontend" / "js" / "search.js").read_text(encoding="utf-8")


def _kinds_js() -> str:
    return (ROOT / "frontend" / "js" / "search-kinds.js").read_text(encoding="utf-8")


def test_a_chat_hit_scrolls_to_the_first_turn_with_the_query_words():
    # The opener moved to search-kinds.js (`finderState.kinds.openChat`); the app's one opener calls it when there are words to find.
    assert "terms: [" in _search_js() and '"chat"].includes(hit.kind) ? finderState.terms()' in _search_js()
    assert "finderState.kinds.openChat({ ...item, id })" in (ROOT / "frontend" / "js" / "things-open.js").read_text(encoding="utf-8")
    source = _kinds_js()
    body = source[source.index("function openChat(hit)") : source.index("finderState.kinds = {")]
    # The chat is opened first, then the turn is found by the typed words.
    assert body.index("openConversation(") < body.index("finderState.terms()")
    assert "chat-messages" in body and "flashRevealed(" in body


def test_the_chat_opener_calls_it_for_a_saved_chat_not_an_ask_turn():
    source = _kinds_js()
    opens = source[source.index("function openChat(hit)") : source.index("finderState.kinds = {")]
    assert 'hit.source === "ask_turns"' in opens
