"""L-chat-350: a web step that failed is said in the answer and in the Why trail."""

from __future__ import annotations

from tessellate.ai import why
from tessellate.api import chat_turn
from tessellate.api.chat_request import _Turn


def test_a_failed_web_tool_is_remembered_by_the_turn():
    t = _Turn()
    chat_turn._fold_break(t, "tool", {"tool": "web_search", "ok": False, "error": "502"})
    assert t.web_failed == "502"
    other = _Turn()
    chat_turn._fold_break(other, "tool", {"tool": "search_notes", "ok": False, "error": "x"})
    assert other.web_failed == ""


def test_the_why_trail_names_the_failed_web_step():
    base = dict(intent="notes", mode=None, matched=2, used=1, composed=False, marks={})
    assert why.WEB_FAILED_LINE in [row["text"] for row in why.lines(**base, web_failed="502")]
    assert why.WEB_FAILED_LINE not in [row["text"] for row in why.lines(**base)]


def test_an_answer_that_already_says_it_gets_no_second_line():
    assert why.says_web_failed("I couldn't reach the web, so here is what your notes say.")
    assert not why.says_web_failed("Your notes mention three kayaks.")
