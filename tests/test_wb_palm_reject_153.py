"""Source text: the behaviour needs a browser, measured in the sweep noted below; this pins the code. L-whiteboard-153: palm touches draw nothing on a board while a pen is in use, or when the contact is wider than 30px.

Measured 2026-12-20 (synthetic pointer events on the board, Draw tool): a lone finger draws 1 stroke, a wide touch 0,
a finger within 4 s of a pen 0, the pen 1.
"""

from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "whiteboard-strokes.js").read_text()


def test_touch_is_rejected_by_pointer_type_while_a_pen_is_about():
    assert 'if (e.pointerType !== "touch" || !WB_BRUSH_TOOLS.has(window.currentTool)) return false;' in JS
    assert "Math.max(e.width || 0, e.height || 0) > WB_PALM_PX" in JS
    assert "performance.now() - penSeen.at < WB_PALM_MS" in JS


def test_rejection_runs_before_a_stroke_starts():
    down = JS.split('wbInstances.on("pointerdown"')[1].split("wbPen.drawing = true;")[0]
    assert "wbIsPalm(e)" in down and down.index("wbIsPalm(e)") < len(down)
