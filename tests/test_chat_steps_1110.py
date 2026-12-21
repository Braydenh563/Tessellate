"""L-chat-1110: a bare /made, /edited or /list opens a stepped panel that fills the command line."""

from __future__ import annotations

from tests._app_js import frontend_text

SRC = frontend_text("chat-steps.js")


def test_it_loads_with_the_ghost_text_piece_of_the_quick_note_bundle():
    assert 'lazyScript("/js/chat-steps.js")' in frontend_text("chat-ghost.js")


def test_only_a_bare_command_opens_it_and_the_steps_mirror_the_server_guides():
    assert r"/^\/(made|edited|list)\s*$/i" in SRC
    for kind in ("notes", "documents", "boards", "mind maps", "reminders", "files"):
        assert f'"{kind}"' in SRC
    for period in ("today", "yesterday", "this week", "last week"):
        assert f'"{period}"' in SRC


def test_it_has_back_cancel_and_escape_and_fills_the_line_through_an_input_event():
    for word in ('"Back"', '"Cancel"', '"Skip"', '"Next"', 'event.key === "Escape"', 'new Event("input"'):
        assert word in SRC
    assert 'aria-pressed' in SRC
