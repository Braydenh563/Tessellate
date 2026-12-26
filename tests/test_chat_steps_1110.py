"""L-chat-1110: a bare /edited or /list opens a stepped panel that fills the command line."""

from __future__ import annotations

from tests._app_js import frontend_text

SRC = frontend_text("chat-steps.js")


def test_it_loads_with_the_ghost_text_piece_of_the_quick_note_bundle():
    assert '("/js/chat-steps.js")' in frontend_text("chat-ghost.js")


def test_only_a_bare_edited_or_list_opens_it_so_no_command_draws_two_helpers():
    """Source text: /made has the "/" argument strip (ai/slash_args.py); a panel too was two helpers at once."""
    from tessellate.ai import slash_args

    assert "made" in slash_args.ARGS and not {"edited", "list"} & set(slash_args.ARGS)
    assert r"/^\/(edited|list)\s*$/i" in SRC
    for kind in ("notes", "documents", "boards", "mind maps", "reminders", "files"):
        assert f'"{kind}"' in SRC
    for period in ("today", "yesterday", "this week", "last week"):
        assert f'"{period}"' in SRC


def test_it_has_back_cancel_and_escape_and_fills_the_line_through_an_input_event():
    for word in ('"Back"', '"Cancel"', '"Skip"', '"Next"', 'event.key === "Escape"', 'new Event("input"'):
        assert word in SRC
    assert 'aria-pressed' in SRC
