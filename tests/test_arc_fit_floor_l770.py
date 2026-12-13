"""Source text: the arc fit runs in the browser on a measured canvas, which no unit route renders.

L770 (owner 2026-11-12): the arc opens no smaller than a readable zoom, like the mind map.
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph-layout.js"


def test_the_arc_scale_has_a_floor_and_is_still_never_magnified():
    js = JS.read_text(encoding="utf-8")
    body = js[js.index("function frameTree(") :]
    body = body[: body.index("function fillTracePickers")]
    # The floor is the mind map's open floor (the merge kept the sharp branch's value; this branch had 0.5).
    assert "const floor = arc ? 0.45 : radial || whole ? 0 : 0.35;" in body
    #: L-graph-71 (fb7a0b4ba) lifts the floor only for a line far too long: a line that nearly fits is
    #: framed whole, so the scale clamps to `lowest`. Intent moved 2026-12-13 (L-graph-85, the owner's
    #: decision): "nearly" was three quarters of the floor (0.3375), now a whole fit of 0.25
    #: (`tests/test_arc_fit_whole_1213.py`). Still floored below it, never magnified.
    assert "const lowest = arc && fit >= ARC_WHOLE_FIT ? 0 : floor;" in body
    assert "const scale = Math.max(lowest, Math.min(1, fit));" in body
