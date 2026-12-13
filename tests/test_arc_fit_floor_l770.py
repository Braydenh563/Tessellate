"""Source text: the arc fit runs in the browser on a measured canvas, which no unit route renders.

L770 (owner 2026-11-12): the arc opens no smaller than a readable zoom, like the mind map.
Lane AF: the readable floor is a screen step between dots (26px, 0.45 of `ARC_FIT.step`), in `arcFrame`.
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph-layout.js"


def test_the_arc_scale_has_a_floor_and_is_still_never_magnified():
    js = JS.read_text(encoding="utf-8")
    body = js[js.index("function arcFrame(") :]
    body = body[: body.index("function frameTree(")]
    assert "const floor = Math.min(1, (vertical ? ARC_FIT.minBeside : ARC_FIT.minStep) / step);" in body
    #: L-graph-71 (fb7a0b4ba): a line that nearly fits (three quarters of the floor) is framed whole;
    #: a line far too long keeps the floor. Never magnified.
    assert "const scale = Math.min(1, fit >= floor * 0.75 ? fit : floor);" in body
