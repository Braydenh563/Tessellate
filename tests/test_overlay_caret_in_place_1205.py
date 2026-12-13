"""Owner 2026-12-05: the desktop companion stuck in the bottom-right corner, teleporting in place about every second.

A caret just right of the figure in its corner: the step-aside trigger reads the idle frame's reach (4 px wider than the
stand at 96 dpi), but `_step_aside` checked the corner with the stand box alone, found it clear, and warped there, the
spot it already stood on, once a second (`evade_ready`). A far move to the current spot is never chosen now, and a
step-aside with nowhere clear to go is dropped until the caret moves. Real engine, shipped frames, a fixed clock.
"""

from __future__ import annotations

import pytest

from tessellate.core.overlay import travel as tv
from tessellate.core.overlay.engine import WARP_MIN
from tests.test_overlay_ride_1670 import AREA, make

STEP = 0.033


def _corner(look: str, gait: str, off: float):
    e, _s = make(look, gait, seed=3)
    k, w = e._scale(), e.size[0]
    e.x = tv.edge_x(1, AREA, w, 4 * k)
    e.y = e.ground_y(e.current_monitor())
    e.roam = False
    cx, cy = e.x + off, AREA[3] - 30
    e.set_caret((cx - 2, cy, cx + 2, cy + 20))
    return e


def _run(e, seconds: float) -> list:
    """The legs begun in `seconds` more of the fixed clock (it carries on from the engine's own `now`)."""
    t, before = max(1.0, e.now + STEP), len(e.legs)
    for _ in range(int(seconds / STEP)):
        e.update(t)
        t += STEP
    return list(e.legs)[before:]


@pytest.mark.parametrize("gait", ["float", "walk"])
@pytest.mark.parametrize("look", ["masculine", "feminine"])
def test_a_caret_by_the_corner_never_warps_it_to_where_it_stands(look: str, gait: str) -> None:
    e = _corner(look, gait, 144)  # measured: 14 to 16 in-place warps in 20 s before the fix
    legs = _run(e, 20.0)
    in_place = [leg for leg in legs if abs(leg[2] - leg[1]) < WARP_MIN * e.size[0]]
    assert in_place == []
    assert len(legs) <= 1


def test_nowhere_clear_drops_the_step_aside_until_the_caret_moves() -> None:
    e = _corner("masculine", "walk", 144)
    w, tries = e.size[0], []
    step_aside = e._step_aside
    e._step_aside = lambda keep, now: (tries.append(now), step_aside(keep, now))
    e.set_caret((AREA[0], AREA[3] - 40, AREA[2], AREA[3]))  # the whole taskbar line: no edge is clear
    assert _run(e, 10.0) == []
    assert len(tries) == 1  # measured before the fix: 10 tries in 10 s, one a second
    e.set_caret((e.x + w / 2 - 2, AREA[3] - 40, e.x + w / 2 + 2, AREA[3]))  # a new caret: it may try again
    assert len(_run(e, 3.0)) == 1
    assert len(tries) == 2
