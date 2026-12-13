"""Source text: the live region and the Ask history preview are read by a
screen reader and the eye; both said "**Also:**" raw (deep audit 1212 ai
row 17). Both go through `plainText` (chat-attach.js), the one helper.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_finished_chat_answer_is_announced_as_plain_text():
    assert "announce(plainText(timeline.text()))" in frontend_text("chat-turn-after.js")


def test_the_ask_history_preview_is_plain_text():
    assert "preview.textContent = plainText(turn.answer_preview);" in frontend_text("ask-history.js")
