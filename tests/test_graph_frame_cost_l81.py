"""L-graph-81: the graph's first draw frame took 200 to 240 ms at 4x CPU on 2,000 notes.

Measured (g67s.js per-frame probe, 2026-12-13): the first frame is drawn while the canvas is still
hidden (opacity 0), only so the fit can balance on the names it seats; gcDraw was 91 to 115 ms of it
(edges, node sprites) and the canvas raster and commit 90 to 120 ms more, for pixels nobody sees: the
fit moves the camera and the reveal asks for a new frame. A frame on a hidden canvas now collects the
notes and seats the names, and paints nothing.
"""

from __future__ import annotations

import re

from tests.test_graph_label_budget_l65 import _function


def test_a_frame_on_a_hidden_canvas_seats_the_names_and_paints_nothing() -> None:
    draw = _function("gcDraw")
    unseen = re.search(r"const unseen = ([^;]+);", draw)
    assert unseen, "the frame knows when nobody can see it"
    #: The canvas's own state is `gcUnrevealed` (L-general-3214: the reveal asks it too); a frame that only seats names paints none either.
    assert "gcUnrevealed(s)" in unseen.group(1)
    hidden = _function("gcUnrevealed")
    assert 's.canvas.style.opacity === "0"' in hidden and "!s.paintMode" in hidden
    # Reduced motion cuts the canvas in at once, so a hidden frame there may be seen for a frame.
    assert "!gcStill()" in hidden
    #: The scene layers, lines and trace moved into `gcDrawUnder` (gcDraw's branch seed), which returns first when unseen.
    assert "gcDrawUnder(f)" in draw
    under = _function("gcDrawUnder")
    assert re.search(r"if \(f\.unseen\) \{[^}]*return;", under), "no lines are built or stroked"
    assert under.index("return;") < under.index("gcDrawEdges(f)")
    # L-graph-131: the same guard now holds both painters (a Tessellation paints tiles, every other layout dots).
    assert re.search(r"if \(!unseen\) \{\s*if \(tess\) [^;]*gcTess\.paint\([^;]*;\s*else (GC\.)?gcPaintNodes\(", draw), "no dots or tiles are painted"
    assert re.search(r"!unseen && (GC\.)?gcDrawLabels\(", draw), "no names are painted"
    # What the balance needs still runs: the notes are collected and the names seated.
    assert "gcCollectNodes(f)" in draw and "gcSeatLabels(f, labelled, drawn)" in draw
    assert "gcFrameEnd(f, drawn)" in draw
