"""L-general-4750 to 4755: one key does one thing on a board, a board left behind answers nothing, a sticky
becomes a reminder or a note, a right-click on a topic is a list, New takes a file, and a board's picture is paper.
Each was reproduced in the running app first (audit2 a-gap2)."""

from __future__ import annotations

from tests._app_js import all_js_text

JS = all_js_text()


def _body(name: str) -> str:
    start = JS.index(f"function {name}(")
    return JS[start : JS.index("\n  }\n", start)]


def test_the_board_owns_the_lock_chord_and_not_on_a_map() -> None:
    assert "wbOwnsShifted(" in _body("wbOwnsChord")
    assert 'if (letter === "l") return !wbIsMap();' in _body("wbOwnsShifted")


def test_a_board_left_behind_answers_no_key() -> None:
    assert 'getElementById("wb-canvas-view")' in _body("wbOwnsChord")
    assert "!wbBoardShown()" in _body("wbMenusKeydownPart1")
    assert '"wb-canvas-view"' in _body("wbBoardShown")


def test_a_right_click_on_a_topic_is_the_list_and_a_hold_the_ring() -> None:
    body = _body("wbOpenContextMenuFor")
    assert "if (held && wbOpenMapRadial(mapNode)) return;" in body
    assert "wbOpenMapNodeMenu(mapNode, clientX, clientY)" in body


def test_stickies_hand_on_a_reminder_and_a_note() -> None:
    assert "remindAbout({ text:" in _body("wbRemindStickies")
    note = _body("wbNoteFromStickies")
    assert '"/entries"' in note and 'wbPushUndo({ action: "noteMade"' in note
    for command in ('id: "sticky-remind"', 'id: "sticky-note"'):
        assert command in JS


def test_new_takes_a_file() -> None:
    assert '"ph:upload-simple From a file"' in JS


def test_a_board_picture_is_drawn_in_the_look_on_screen() -> None:
    """L-whiteboard-2503: it was drawn on paper for both looks, a white card in a dark Library. Kept per look now."""
    assert "repaintThemeAtOnce.onPaper" not in JS
    assert "thumbnail?fp=${state.fp}&look=${look}" in JS and "&look=${look()}" in JS
