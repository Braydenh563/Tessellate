"""Source text: the menu entries are a JS table built on a right-click, so the labels are read from the source; L-mindmap-46: boundary fills and topic stickies are stored, drawn and menu-reachable."""
from pathlib import Path

from tessellate.api.wb_map import MAP_CONTENT_FIELDS
from tessellate.api.wb_model import WhiteboardObjectData

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"


def test_fields_are_stored():
    assert {"boundary_fill", "sticky_note"} <= set(MAP_CONTENT_FIELDS)
    d = WhiteboardObjectData(boundary_fill="blue", sticky_note="check the budget")
    assert d.boundary_fill == "blue" and d.sticky_note == "check the budget"


def test_a_board_sticky_still_saves():
    """The topic's note was first stored as `sticky`, a second field of that name, which replaced the board sticky's
    `sticky: bool`: every new board sticky was refused with a 422 (deepflows SHARD=2, "wanted one new object, found 0")."""
    d = WhiteboardObjectData(content="", sticky=True, bg="#fff4a3")
    assert d.sticky is True


def test_fill_pattern_and_sticky_length_rejected():
    import pytest

    with pytest.raises(Exception):
        WhiteboardObjectData(boundary_fill="chartreuse")
    with pytest.raises(Exception):
        WhiteboardObjectData(sticky_note="x" * 201)


def test_menu_palette_and_lazy_rows():
    menu = (JS / "whiteboard-ctxmenu.js").read_text() + (JS / "whiteboard-map-more.js").read_text()  # the entries moved to helpers there
    for label in ("Box this branch", "Fill the boundary", "Add a sticky note", "Remove the sticky note"):
        assert label in menu
    assert "Add a sticky note" in (JS / "whiteboard-map-edit.js").read_text()
    stamps = (JS / "whiteboard-map-more.js").read_text()
    for name in ("stickyMarks", "editSticky", "fillBoundary", "labelChip"):
        assert name in stamps


def test_render_marks_fill_and_exports_stickies():
    mp = (JS / "whiteboard-map.js").read_text()
    assert "data-fill" in mp or "dataset.fill" in mp
    assert "stickyMarks" in mp
    css = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text()
    assert css.count('.wb-map-boundary[data-fill="') == 7
