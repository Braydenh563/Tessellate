"""Source text: the drawn spot needs a canvas; the pixel check (ink under the spot on 3 of 3 flagged notes, none on an unflagged one) is in the CHANGELOG, this pins the wiring (L-graph-127)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_frame_draws_the_reference_mark_and_help_says_so():
    frame = (ROOT / "frontend/js/graph-canvas-frame.js").read_text(encoding="utf-8")
    assert "if (!tess) GC.gcDrawRefMarks(f, drawn);" in frame
    regions = (ROOT / "frontend/js/graph-canvas-regions.js").read_text(encoding="utf-8")
    assert "if (!node.has_refs || node._dim) continue;" in regions
    html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    assert "a small dark spot on it means the note has references" in html
