"""L-general-472: Next on the notes pager left the scroll at the foot of the new page (3,727 of 3,760 px; first
visible row 19 of 22), because the scroll ran before the list's chunked redraw and the heading is sticky. The
first chunk of the new page now scrolls the list to the top and focuses its first row."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_page_turn_asks_for_the_landing_and_the_first_chunk_does_it():
    wiring = frontend_text("settings-wiring.js")
    turn = wiring[wiring.index("const turnNotesPage = ") :]
    turn = turn[: turn.index("};")]
    assert "noteEngine.landOnFirst = true" in turn
    assert "scrollIntoView" not in turn
    view = frontend_text("notes-list-view.js")
    assert "if (noteEngine.landOnFirst) noteEngine.landOnFirstNote(list);" in view
    land = view[view.index("noteEngine.landOnFirstNote = function") :]
    land = land[: land.index("\n};\n")]
    assert 'scrollTo({ top: 0' in land
    assert "noteWindow.fill(run)" in land  # a page that arrives as a collapsed run is opened first
    assert "first.focus({ preventScroll: true })" in land
