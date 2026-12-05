"""L770 (owner 2026-11-12): the arc opens no smaller than a readable zoom, like the mind map.

Reads source text because the arc fit runs in the browser on a measured canvas, which no unit route renders.
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph-layout.js"


def test_the_arc_scale_has_a_floor_and_is_still_never_magnified():
    js = JS.read_text(encoding="utf-8")
    body = js[js.index("function frameTree(") :]
    body = body[: body.index("function fillTracePickers")]
    assert "const arcFitFloor = 0.5;" in body
    assert "arc ? Math.max(arcFitFloor, Math.min(1, fit))" in body
