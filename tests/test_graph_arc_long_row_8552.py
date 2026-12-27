"""Source text: the helper is run in node; the frame and balance that call it need a browser, so their calls are
read. A row too long to fit is panned, so a side inset for the minimap cannot keep it out from
under that corner (L-general-8552, 2,000 notes at 1280x800 and 2560x1440). It keeps the room across the row."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_PANE = (ROOT / "frontend" / "js" / "graph-canvas-pane.js").read_text(encoding="utf-8")


def _function(name: str) -> str:
    start = _PANE.index(f"function {name}(")
    return _PANE[start : _PANE.index("\n  }\n", start) + 4]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_long_row_starts_past_the_minimap_across_it() -> None:
    script = (
        "const gcTab = {};\n"
        + _function("gcArcBandInsets")
        + """
const ins = { top: 60, right: 30, bottom: 70, left: 30, corner: { left: 4, right: 190, top: 50, bottom: 186 } };
const box = (w, h) => ({ box: { left: 0, right: w, top: 0, bottom: h } });
const run = (a, vertical) => [gcArcBandInsets(a, ins, "band", vertical, 1200, 570, true), gcTab.arcBand, gcTab.arcClear];
console.log(JSON.stringify([run(box(44000, 500), false), run(box(500, 44000), true), run(box(900, 500), false)]));
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    row, column, short = json.loads(out.stdout)
    under = {"top": 186, "right": 30, "bottom": 70, "left": 30, "least": 0}
    assert row == [under, False, under], "and the balance centres it there"
    assert (column[0]["left"], column[0]["top"]) == (190, 60)
    assert short == ["band", True, None], "a row that fits is inset as before"
    assert "gcArcBandInsets(a, ins, gcFitInsets(gcTab, true)," in _function("gcFrameArc")


def test_the_balance_counts_an_arc_drawn_right_to_left() -> None:
    """Source shape: the balance took a reversed link's height as 1 px and moved the drawing up under the minimap."""
    body = _function("gcBalanceArc")
    assert "Math.abs(down ? l.target.y - l.source.y : l.target.x - l.source.x)" in body
    assert ">= gcArcLeast(s)" in body and "s.arcClear.least ?? ARC_CLEAR_RISE" in _PANE, "a long row's arcs give up height for the names"
