"""Source text: the shipped scripts' drag pick-up path, whose cost needs a browser this suite does not run; what was measured in the app is below.

L-mindmap-49: a mind map pick-up at 200 topics and 4x CPU was 200 to 500 ms. A CDP profile of the
first drag step put three avoidable costs in it: the app-wide pointermove read the toast box's rect
(a forced layout on every move of every drag, with no toast up), the trash target's rect was read
right after showing it (another forced layout), and a carried branch tested every inside line's
path text although the drag layer carries those lines whatever their path. Sampled JS in the step
went from 126 ms to 67 to 76 ms (mapperf.js PICK_PROFILE, two runs each).
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_the_toast_peek_reads_no_layout_while_there_is_no_toast():
    text = (JS / "status.js").read_text()
    body = text[text.index('document.addEventListener("pointermove", ({ clientX: x, clientY: y })'):]
    guard = body.index('if (!$("toast-box")?.childElementCount)')
    assert guard < body.index("getBoundingClientRect()")


def test_the_trash_box_is_read_from_the_next_layout_not_forced():
    text = (JS / "whiteboard.js").read_text()
    show = text[text.index("if (!wbTrash.rect) {"): text.index("const r = wbTrash.rect;")]
    assert "getBoundingClientRect" not in show
    assert "new IntersectionObserver" in show and "entry.boundingClientRect" in show


def test_a_carried_branch_skips_the_path_text_test():
    text = (JS / "whiteboard-stacking.js").read_text()
    rigid = text[text.index("const rigidEdge = (edge) => {"): text.index("rigidEdges.push")]
    assert 'if (!carried && (!pointsOnly.test(el.getAttribute("d")' in rigid
