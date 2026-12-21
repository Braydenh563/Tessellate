"""L-general-1009: the top-edge hang has a reach (engine_consts.HANG_REACH), and the hang frame follows the facing."""

from __future__ import annotations

import pytest

from tessellate.core.overlay import engine_consts as consts
from tests.test_overlay_ride_1670 import AREA, drag, make, run_until


def _head_offset(e) -> float:
    """Pointer y to head y while held: the pointer grips the figure's centre, the head sits at the held box's top."""
    return e._ride_box("held")[1] - e.size[1] / 2


def _release_with_head_at(gap: float):
    """Release at x=960 with the head `gap` px under the work area's top."""
    e, _s = make()
    e.update(0.0)
    pointer_y = round(AREA[1] + gap - _head_offset(e))
    t = drag(e, (960, pointer_y))
    return e, t


def test_the_reach_is_a_share_of_the_figure_height() -> None:
    assert 0 < consts.HANG_REACH < 1


def test_a_head_just_inside_the_reach_hangs_and_just_outside_does_not() -> None:
    probe, _ = make()
    reach = consts.HANG_REACH * probe.size[1]
    inside, t = _release_with_head_at(reach - 4)
    run_until(inside, "hang", t)
    assert inside.state == "hang"
    outside, t2 = _release_with_head_at(reach + 12)
    run_until(outside, "stand", t2, limit=8.0)
    assert outside.state != "hang"


@pytest.mark.parametrize("facing", [-1, 1])
def test_the_hang_frame_is_mirrored_with_the_facing(facing: int) -> None:
    e, t = _release_with_head_at(2)
    e.facing = facing
    t = run_until(e, "hang", t)
    out = e.update(t + 0.016)
    assert e.state == "hang"
    assert bool(out.flip) == (facing < 0)
