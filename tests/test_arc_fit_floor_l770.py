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
    assert "const scale = Math.max(floor, Math.min(1, fit));" in body
