"""Source text: the toast's words come from a browser click, so the handler is read as text. L-whiteboard-113.

The delete-board toast named the picker option's text ("Mind map · Plans (3 topics)"). The name now comes
from the board's own row, falling back to the option's `data-title`, never its decorated text.
"""

from __future__ import annotations

from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "frontend/js/whiteboard-clipboard.js").read_text()


def test_delete_board_names_the_board_not_the_picker_text():
    start = SRC.index("async function wbDeleteCurrentBoard()")
    body = SRC[start : SRC.index("\n  }\n", start)]
    assert "mapBoardById(boardId)?.title" in body
    assert "dataset?.title" in body
    assert "textContent" not in body
