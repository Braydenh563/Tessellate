"""Source text: the camera and the drawn names need a canvas; the measured numbers are in the CHANGELOG, this pins the wiring (L-graph-130)."""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def _text(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_a_force_fit_does_not_balance_a_layout_it_did_not_fit():
    """The force fit's glide ended after a switch to Tessellation and moved it (k 0.741 to 0.765)."""
    body = _text("graph-render.js").split("const kindAtFit", 1)[1].split("};", 1)[0]
    assert "gcTab.layoutKind === kindAtFit" in body


def test_the_treemap_frame_is_centred_in_the_free_map_and_leaves_no_corner():
    """Changed 2026-12-24: the box fills the width, and framed whole it hides the minimap, so no corner is kept."""
    layout = _text("graph-layout.js")
    assert "whole ? gcFitInsets(gcTab, false)" in layout
    assert "gcWholeShift" not in layout + _text("graph-canvas-frame.js")
