"""Source text: the fit, the balance and the sliced seating need a live canvas, d3 zoom and the
layout worker, so their wiring is read; the fade step runs under node.

L-graph-82: on a 2,000-note map at 4x CPU a full frame takes 300 to 480 ms
(canvas raster), and `gcFadeStep` read every gap over 100 ms as an idle spell
and stepped one 16.7 ms frame, so the L-graph-37 landing rule never fired and
each name fade dragged over about 14 full frames (about 4 s of long tasks after
the open settled). A frame the previous frame asked for is not an idle spell:
its gap is the real frame time. These run the step under node."""

from __future__ import annotations

import pytest

from tests.test_graph_hover_fade import _run, needs_node


def _step(state: str) -> float:
    return _run(f"process.stdout.write(JSON.stringify({{ step: gcFadeStep({state}, false) }}));")["step"]


@needs_node
def test_a_slow_chained_frame_on_a_big_map_lands_the_fade():
    """A frame asked for by the one before, 300 ms later, on 2,000 notes lands the fade."""
    assert _step("{ fadeLast: performance.now() - 300, selfFrames: 1, nodes: new Array(2000) }") == 1


@needs_node
def test_a_frame_after_an_idle_spell_is_still_one_ordinary_frame():
    """Nobody asked for the frame (selfFrames 0): the long gap stays an idle spell, one 16.7 ms step."""
    assert _step("{ fadeLast: performance.now() - 300, selfFrames: 0, nodes: new Array(2000) }") == pytest.approx(16.7 / 180)


@needs_node
def test_a_slow_chained_frame_on_a_small_map_takes_its_real_time_capped():
    """On a small map a slow chained frame steps its real gap, capped at 64 ms, and does not land."""
    assert _step("{ fadeLast: performance.now() - 300, selfFrames: 2, nodes: new Array(100) }") == pytest.approx(64 / 180)


@needs_node
def test_a_map_whose_full_draw_is_dear_lands_the_fade_on_its_first_frame():
    """L-graph-2601: a 40 ms draw on 2,000 notes cannot play a 180 ms fade; its first frame lands it."""
    assert _step("{ fadeLast: performance.now() - 16, selfFrames: 0, drawCost: 40, nodes: new Array(2000) }") == 1


@needs_node
def test_a_cheap_draw_or_a_small_map_still_fades():
    """A fast machine's 2,000 notes (12 ms a draw) and a small map with a dear one keep their fade."""
    for state in ("drawCost: 12, nodes: new Array(2000)", "drawCost: 40, nodes: new Array(100)"):
        assert _step("{ fadeLast: performance.now() - 16, selfFrames: 0, " + state + " }") < 1


def _fn_src(path: str, name: str) -> str:
    import re
    from pathlib import Path

    text = (Path(__file__).resolve().parent.parent / path).read_text()
    found = re.search(rf"^  function {name}\(.*?^  \}}", text, re.S | re.M)
    assert found, name
    return found.group(0)


def test_a_costly_map_balances_its_fit_in_one_instant_step():
    """On a costly map (`gcTickSnaps`) the balance lands at once and asks for no second pass."""
    body = _fn_src("frontend/js/graph-canvas-motion.js", "gcBalanceFit")
    assert "const once = gcTickSnaps(s);" in body
    assert "if (passes <= 0 || once) return;" in body
    assert "if (once || still || " in body


def test_a_costly_map_frames_its_settle_through_the_balance_alone():
    """The settle's fit on a costly map is the balance's one move, not a 500 ms glide and then the balance."""
    body = _fn_src("frontend/js/graph-canvas-worker.js", "gcFitAtEnd")
    assert "GC.gcTickSnaps(s)" in body and "s.fitCheck = 1;" in body
    end = _fn_src("frontend/js/graph-canvas-worker.js", "gcOnWorkerEnd")
    assert "fitGraphToView" not in end and end.count("gcFitAtEnd(s)") == 2


def test_a_sub_percent_camera_move_keeps_the_seating():
    """A seating made at a zoom within 1% of this one, from the same notes and dots, is carried, not redone."""
    body = _fn_src("frontend/js/graph-canvas-frame-more.js", "gcSeatSliced")
    assert "gcSeatNear(kept, job, sig)" in body
    near = _fn_src("frontend/js/graph-canvas-frame-more.js", "gcSeatNear")
    assert "Math.abs(job.f.k / kept.k - 1) < 0.01" in near
    assert "gcSeatLoose(kept.sig) === gcSeatLoose(sig)" in near
