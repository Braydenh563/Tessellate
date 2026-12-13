"""Source text: the board's keys and clone-and-connect run in a browser, so they are read as text. L-mindmap-34.

Clone-and-connect is a board tool: its commands are `surface: "board"`, `wbCloneSource` returns null
on a map and no edge arrows are drawn there, because a tree grows by its branches (Tab a child, Enter
a sibling) and cannot hold a free copy joined by a loose connector (MINDMAP_PLAN: "A map does not show
the board's Insert and Arrange menus"). On a map its chord, Alt+Shift+Arrow, fell through to the
Shift nudge and moved the selected card or topic 10px without a word (measured 2026-12-12: cards
1 -> 1, x 316 -> 326), and a direct call told the person to select the card they had selected. Now
the chord on a map keeps the selection where it is and says how a map adds a joined topic.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = (ROOT / "frontend/js/whiteboard-menus-keys.js").read_text()
PLACE = (ROOT / "frontend/js/whiteboard-place.js").read_text()


def _clone_connect() -> str:
    start = PLACE.index("async function wbCloneConnect(")
    return PLACE[start : PLACE.index("\n  }\n", start)]


def test_the_chord_is_taken_on_a_map_with_a_selection():
    start = KEYS.index("//: Clone and connect: Alt+Shift+Arrow")
    block = KEYS[start : KEYS.index("return null;", start)]
    #: The map-with-a-selection test moved into wbCloneKeyFor (the branch seed split it out);
    #: the block asks the helper, and the helper still takes the chord on a map.
    assert "wbCloneKeyFor(e)" in block
    at = KEYS.index("function wbCloneKeyFor(")
    assert "wbIsMap() && (wbSelectedItem || wbMultiSelection.size)" in KEYS[at : KEYS.index("\n  }\n", at)]  # the file is wrapped, so its functions close at two spaces
    # Before the arrow nudge, so the card does not move.
    assert start < KEYS.index("// Arrow-key nudge, asked for directly.")


def test_clone_connect_says_why_on_a_map():
    body = _clone_connect()
    guard = body.index("if (wbIsMap())")
    assert guard < body.index("const source = wbCloneSource();")
    said = body[guard : body.index("return;", guard)]
    assert "Tab adds a child" in said and "Enter a sibling" in said
    assert "clearWbSelection" not in said
