"""Source text: the zoom keys and the edge drag are pointer and key handlers whose measured result (Ctrl+= 14.72 to
19.32 px, Ctrl+- twice to 12.16 px, a 100 px edge drag took the page 699 to 495, reopening restored both) needs a
running app, so this pins the wiring. L-documents-245."""
from pathlib import Path

SRC = Path("frontend/js/documents-view-size.js").read_text(encoding="utf-8")


def test_zoom_keys_and_edge_drag_are_per_document():
    assert 'const DOC_VIEW_KEY = "doc-view-by-doc"' in SRC
    assert "docViewSave({ size })" in SRC and "docViewSave({ measure: width })" in SRC
    assert '{ "=": 1, "+": 1, "-": -1, "_": -1 }[event.key]' in SRC
    assert 'document.addEventListener("doc-shown", (event) => docShowView(event.detail?.id))' in SRC


def test_the_saved_map_is_capped():
    assert "ids.slice(0, Math.max(0, ids.length - 200))" in SRC


def test_edge_cursor_rule_exists():
    assert "doc-measure-edge" in Path("frontend/css/library-lazy.css").read_text(encoding="utf-8")
