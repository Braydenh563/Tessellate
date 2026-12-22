"""Source text: a key handler wired at load on the whole page; no DOM here to press Enter in.

Audit a3: Enter in the graph card's Tags box did nothing (only Ctrl+Enter or
the Save button). A one-line field takes Enter as "save"; the note's own text
keeps it as a new line."""

from pathlib import Path


def test_enter_in_the_tags_box_saves_the_card() -> None:
    text = (Path(__file__).parent.parent / "frontend/js/graph.js").read_text(encoding="utf-8")
    handler = text.split('$("graph-popup").addEventListener("keydown"')[1].split("\n  });\n")[0]
    assert 'e.target.id === "graph-popup-tags"' in handler
    assert 'e.key === "Enter"' in handler and "!e.isComposing" in handler
    assert "saveGraphPopup()" in handler
