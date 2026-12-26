"""Audit 1028 E50: on a phone the chat title gets the header row.

Four icons beside the title left it 94px and clipped to "what do I know ab...".
Fork and Compress left the head for good on 2026-12-22, at every width: they
stood there as two unnamed icons beside the same rows in the header's menu.
The rest of the audit row was done before this: the no-model line
is a two-row grid with a close (94px, was about 190) and the sources are one
collapsed line that opens a sheet of one-line rows (measured 55px each, was
115px cards)."""

from __future__ import annotations

from tests._app_js import FRONTEND_DIR, frontend_text


def test_fork_and_compress_leave_the_row_on_a_phone():
    html = (FRONTEND_DIR / "surfaces" / "chat.html").read_text(encoding="utf-8")
    assert 'id="chat-fork"' not in html and 'id="chat-compress"' not in html


def test_the_menu_still_reaches_both_actions():
    js = frontend_text("chat.js")
    menu = js[js.index("function mountChatActionsMenu(") :].split("\n}\n")[0]
    assert 'ph:git-branch Fork this chat' in menu and 'chatForks("fork")' in menu
    assert "Compress the earlier messages" in menu and "compressChatContext()" in menu
