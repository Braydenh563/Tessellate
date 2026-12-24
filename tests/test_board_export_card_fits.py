"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-whiteboard-1581: the export dialog fits the window and opens on the whole board with nothing selected."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_card_is_capped_to_the_window():
    css = (ROOT / "frontend/css/board-lazy.css").read_text()
    start = css.index(".wb-export-card {")
    block = css[start : css.index("}", start)]
    assert "max-height: calc(100dvh" in block
    # What scrolls moved from the card to its body (2026-12-22), so the head and Export hold still.
    start = css.index(".wb-export-body {")
    body = css[start : css.index("}", start)]
    assert "overflow-y: auto" in body and "min-height: 0" in body


def test_scope_defaults_to_whole_without_a_selection():
    js = (ROOT / "frontend/js/whiteboard-export.js").read_text()
    assert 'let scope = hasSelection ? "selection" : "whole";' in js
