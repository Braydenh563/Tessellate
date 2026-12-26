"""Source text: the arc fit runs in the browser on a measured canvas, which no unit route renders.

L770 (owner 2026-11-12): the arc opens no smaller than a readable zoom, like the mind map.
Lane AF: the readable floor is a screen step between dots (22px since L-graph-87, which framed 1280x800 at Spread 80 whole), in `arcFrame`.
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph-layout.js"


def test_the_arc_scale_has_a_floor_and_is_still_never_magnified():
    js = JS.read_text(encoding="utf-8")
    body = js[js.index("function arcFrame(") :]
    body = body[: body.index("function frameTree(")]
    assert "const floor = Math.min(1, (vertical ? ARC_FIT.minBeside : ARC_FIT.minStep) / step);" in body
    #: L-graph-71 (fb7a0b4ba): a line that nearly fits is framed whole; a line far too long keeps the
    #: floor. "Nearly" is three quarters of the floor or, since L-graph-85 (the owner's decision), a whole
    #: fit of 0.25 (`tests/test_arc_fit_whole_1213.py`). Never magnified.
    assert "const lowest = fit >= Math.min(ARC_WHOLE_FIT, floor * 0.75) ? 0 : floor;" in body
    assert "const scale = Math.max(lowest, Math.min(1, fit));" in body
