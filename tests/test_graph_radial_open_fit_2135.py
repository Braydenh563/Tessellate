"""Source text: the framing needs a canvas; the numbers are in HISTORY. L-graph-2135: a radial's balance may go below the dot-fit's 0.25 floor so it opens whole."""

from pathlib import Path

from tests._js_scope import unwrapped

APP = unwrapped(Path("frontend/js/graph-render.js").read_text())
JS = Path("frontend/js/graph-canvas-motion.js").read_text()


def test_floor_is_a_parameter_not_a_literal():
    a = APP.index("function graphFitFrame(")
    body = APP[a : APP.index("\n}\n", a)]
    assert "floor = GRAPH_FIT_FLOOR" in body and "Math.max(floor," in body and "Math.max(0.25," not in body
    b = APP.index("function graphFitClear(")
    assert "k >= floor" in APP[b : APP.index("\n}\n", b)]


def test_radial_balance_uses_the_whole_floor():
    a = JS.index("function gcBalanceFit(")
    body = JS[a : JS.index("\n  }\n", a)]
    assert "gcFitFloor(s)" in body and "s.tree?.radial ? GRAPH_WHOLE_FLOOR : GRAPH_FIT_FLOOR" in APP
    assert "graphFitFrame(box, W, H, insets, over, floor)" in body
    assert "GRAPH_WHOLE_FLOOR = 0.05" in APP
