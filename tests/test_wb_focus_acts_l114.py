"""Source text: focus and live-region behaviour is read from the handlers, and measured in a browser sweep. L-whiteboard-114.

Where focus goes, per act: Esc from the canvas menu returns to the board (`openMenuAtPoint`'s returnFocus), Esc
from the ? sheet to its opener or the board, Clear's confirm to the board, Delete board to the list's heading
(the board is gone), Delete on an item stays on the board and says what went and how many are left.
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend/js"


def test_the_canvas_menu_returns_focus_to_the_board():
    src = (JS / "whiteboard-pointer.js").read_text()
    assert 'openMenuAtPoint(items, "This board", clientX, clientY, boardEl())' in src
    assert 'openMenuAtPoint(items, "This map", clientX, clientY, boardEl())' in src


def test_delete_board_puts_focus_on_the_list_heading():
    src = (JS / "whiteboard-clipboard.js").read_text()
    start = src.index("async function wbDeleteCurrentBoard()")
    body = src[start : src.index("\n  }\n", start)]
    assert 'querySelector("h2")' in body and "heading?.focus(" in body


def test_deleting_an_item_is_announced():
    src = (JS / "whiteboard-bar.js").read_text()
    start = src.index("function deleteWbSelection()")
    body = src[start : src.index("\n  }\n", start)]
    assert body.count("wbAnnounceDeleted(") == 2
    assert "Deleted ${said}." in src
