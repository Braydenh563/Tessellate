"""Audit a3: Enter in the graph card's Tags box did nothing (only Ctrl+Enter or
the Save button). A one-line field takes Enter as "save"; the note's own text
keeps it as a new line."""

from tests._app_js import app_js_text


def test_enter_in_the_tags_box_saves_the_card() -> None:
    handler = app_js_text().split('$("graph-popup").addEventListener("keydown"')[1].split("\n  });\n")[0]
    assert 'e.target.id === "graph-popup-tags"' in handler
    assert 'e.key === "Enter"' in handler and "!e.isComposing" in handler
    assert "saveGraphPopup()" in handler
