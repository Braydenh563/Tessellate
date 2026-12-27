"""A Notes sub-tab switch lays the list out once: the Connections column hides and shows with Browse (L-general-529).

Measured (4x CPU, 202 notes, Cards at 1440 x 900, the agent's `sub.js`, Capture, Ask or Goals back to Your notes):
the column was hidden on leaving Browse by `renderNotesRail` (its Browse check) and shown again by the same render
120 ms after the return, so the list was drawn at 509 px, then at 354 px when the column came back: two refits of
the held cards' details lines, 61 to 148 ms of `fitNoteMetasDue` each. Now the switch writes the column's state in
the write that shows or hides Browse, and the render leaves it alone while Browse is away. Source text, because a
frame's cost is a timing a unit test cannot assert.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def _fn(src: str, head: str, size: int) -> str:
    return src[src.index(head) :][:size]


def test_the_switch_moves_the_column_with_browse() -> None:
    body = _fn(frontend_text("navigation-tabs.js"), "function showNotesSection(", 6000)
    assert 'scheduleNotesRail(wanted === "browse");' in body


def test_the_column_follows_in_one_write() -> None:
    body = _fn(frontend_text("notes-list-load.js"), "function scheduleNotesRail(browse) {", 1100)
    assert "rail.hidden = true" in body and "rail.hidden = false" in body
    # By the stylesheet since L-general-12852 (tests/test_notes_rail_resize.py): no second flag to fall behind.
    assert "handle" not in body, "the drag handle goes and comes with the column"
    assert body.index("rail.hidden = false") < body.index("setTimeout(renderNotesRail"), "shown in the switch, not 120 ms on"


def test_the_render_leaves_the_column_while_browse_is_away() -> None:
    body = _fn(frontend_text("notes-list-load.js"), "async function renderNotesRail() {", 1400)
    guard = 'if ($("browse")?.classList.contains("hidden")) return;'
    assert guard in body
    assert body.index(guard) < body.index("rail.hidden = true")
