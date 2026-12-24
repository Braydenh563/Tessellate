"""L-whiteboard-147: a phone opens a board at a readable zoom, not a 21% fit."""

from tests._app_js import frontend_text

GROUPS = frontend_text("whiteboard-groups.js")
BOARDS = frontend_text("whiteboard-boards.js")
SHAPES = frontend_text("whiteboard-shapes.js")


def test_phone_floor_is_a_readable_scale():
    assert "const WB_BOARD_PHONE_MIN_SCALE = 0.5;" in SHAPES


def test_open_and_template_start_use_the_frame_helper():
    # Without its old bounds guard (1222): an empty board is framed too, at 100%.
    assert "an empty one at 100%.\n  wbFrameBoardOnOpen();" in GROUPS
    assert 'if (board.type !== "map") wbFrameBoardOnOpen();' in BOARDS


def test_frame_helper_floors_only_narrow_boards_and_stops_refitting():
    start = GROUPS.index("function wbFrameBoardOnOpen()")
    body = GROUPS[start : GROUPS.index("\n  }\n", start)]
    assert "WB_MAP_PHONE_MAX_WIDTH" in body and "wbIsMap()" in body
    assert "WB_BOARD_PHONE_MIN_SCALE" in body
    assert "wbFit.on = false" in body
