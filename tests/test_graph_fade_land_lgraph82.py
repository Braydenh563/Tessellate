"""L-graph-82: on a 2,000-note map at 4x CPU a full frame takes 300 to 480 ms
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
