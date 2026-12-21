"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-whiteboard-1581: the export dialog fits the window and opens on the whole board with nothing selected."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_card_is_capped_to_the_window():
    css = (ROOT / "frontend/css/board-lazy.css").read_text()
    start = css.index(".wb-export-card {")
    block = css[start : css.index("}", start)]
    assert "max-height: calc(100dvh" in block and "overflow-y: auto" in block


def test_scope_defaults_to_whole_without_a_selection():
    js = (ROOT / "frontend/js/whiteboard-export.js").read_text()
    assert 'let scope = hasSelection ? "selection" : "whole";' in js
