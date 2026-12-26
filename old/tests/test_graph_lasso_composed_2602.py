"""Source text: the effect needs a browser this suite does not run; measured in the app.

L-graph-2602: a lasso repainted the whole 2,000-note map on every pointer move
(26 to 32 long tasks, max 272 to 310 ms at 4x CPU). The outline changes nothing
under it, so a move composes the kept layer and strokes the outline on top.
"""

from __future__ import annotations

from tests._js_scope import canvas_text

JS = canvas_text()


def _between(start: str, end: str) -> str:
    a = JS.index(start)
    return JS[a : JS.index(end, a)]


def test_a_lasso_move_is_a_cheap_frame():
    wired = _between("function gcWireLasso(", "function gcDrawTraceEnds(")
    assert "gcRequestDraw(s, true);" in wired[: wired.index("const finish")]


def test_the_outline_is_never_baked_into_a_scene_layer():
    assert "s.lasso" not in _between("function gcDrawSelection(", "function gcDrawLassoOver(")
    assert "if (!s.paintMode) gcDrawLasso(ctx, k, s);" in JS


def test_a_composed_frame_strokes_it_on_a_fresh_copy_of_the_map():
    composed = _between("function gcDrawComposed(s) {", "function gcDrawLight(")
    assert "gcDrawLassoOver(s, t);" in composed
    over = _between("function gcDrawLassoOver(", "function gcDrawLasso(ctx")
    assert "s.baseKey = null;" in over and "gcDrawLasso(s.ctx, t.k, s);" in over
    assert "s.lasso" in _between("function gcWarmLeftToBands(s) {", "//: One band of the warm")
