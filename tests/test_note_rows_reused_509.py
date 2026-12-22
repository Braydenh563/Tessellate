"""A typed query hands back the rows the last one drew, with the query's parts drawn again (L-general-509).

Measured numbers are in the CHANGELOG line and the ledger row (4x CPU, 225 notes, interleaved A/B, typing
"garden" and clearing it). Source text, because a frame's length is not something a unit test can assert;
what is asserted is the contract that keeps a reused row correct.
"""

from tests._app_js import frontend_text

VIEW = frontend_text("notes-list-view.js")
CARD = frontend_text("entry-card.js")
WIRING = frontend_text("settings-wiring.js")


def _between(text: str, start: str, end: str = "\n}\n") -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def test_only_the_search_box_redraw_reuses() -> None:
    begin = _between(VIEW, "noteWindow.reuseBegin = () => {", "\n};\n")
    assert "renderEntries.typed && noteWindow.state === state" in begin
    assert "renderEntries.typed = false;" in begin, "a flag left set would let the next redraw of any kind reuse"
    assert "renderEntries.again();" in _between(WIRING, "noteSearchDebounceTimeout = setTimeout(() => {", "}, 150);")
    typed = _between(VIEW, "renderEntries.again = () => {", "\n};\n")
    # Review 2026-12-13: a typed draw that returns early or only grows never reaches `reuseBegin`, so the flag is
    # cleared straight after the draw.
    assert typed.index("renderEntries.typed = true;") < typed.index("renderEntries();") < typed.index("renderEntries.typed = false;")
    # The map is read for one draw only: rows built later on scroll or unfold are built afresh.
    after = VIEW.split("renderWindowed(\n    list,", 1)[1].split("afterChunk: () => {", 1)[1]
    assert "noteWindow.reuse = null;" in after.split("applyEntryListTabOrder", 1)[0]


def test_the_state_a_row_shows_is_in_the_key() -> None:
    begin = _between(VIEW, "noteWindow.reuseBegin = () => {", "\n};\n")
    for part in ("notesViewMode", "selectMode", "selectedIds", "expandedRows", "expandedNotes", "linkSource", "inlineAction", 'appState.get("note")'):
        assert part in begin, part


def test_a_row_is_reused_for_the_same_note_object_only() -> None:
    reuse = _between(VIEW, "noteWindow.reused = (entry, depth, build) => {", "\n};\n")
    assert "was.entry === entry && was.depth === depth && !was.li.isConnected" in reuse
    assert "was.li.repaint()" in reuse


def test_the_list_draw_goes_through_reuse() -> None:
    draw = VIEW.split("renderWindowed(\n    list,", 1)[1].split("afterChunk", 1)[0]
    assert "noteWindow.reused(entry, depth, () => entryItem(" in draw
    assert "if (!grown) noteWindow.reuseBegin();" in VIEW


def test_repaint_draws_every_part_a_query_changes() -> None:
    repaint = _between(CARD, "li.repaint = () => {", "\n    };\n")
    assert "fillContent();" in repaint, "the marked words"
    assert '"row-enter"' in repaint, "a row put back would replay its fade"
    assert "meeting-open" in repaint and ".say?.()" in repaint
    assert "searchLines(li, entry, options, meta);" in repaint, "the reason and review lines"


def test_search_lines_replace_their_old_selves() -> None:
    lines = _between(CARD, "function searchLines(li, entry, options, meta) {", "function searchHighlightTerms(")
    assert 'li.querySelectorAll(":scope > .entry-why, :scope > .entry-review")' in lines
    assert "meta.after(...lines);" in lines
