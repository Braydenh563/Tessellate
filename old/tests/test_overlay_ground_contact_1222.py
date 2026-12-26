"""How the desk companion meets the ground (L-general-3301, the owner's report of 2026-12-22: falling, it reached the ground
rotated wrongly and floated for a bit before it righted itself).

Every number is read off the picture drawn that tick, not the engine's own idea of its box: the gap between its lowest
drawn row and the line it lands on, the turn it makes after the touch, and the time from the touch to upright. Real
sprites, a fixed 60 Hz clock. Measured over 192 falls per gait (`scratchpad` grid: 60 to 800 px, 0 to 1500 px/s, eight
tilts and spins, 96 and 192 dpi), before and after:

* walker: gap after the touch 17 px (median) and 34 (worst), over 3 px for 1.05 s, up to 16 px into the floor, turns of up
  to 392 degrees; now 1 to 2 px, 4 at worst, one eased turn the short way, never over 182 degrees.
* floater: upright 15 to 38 px over its line for about 1 s, then a 12 px step down; now 1 px and no step.
"""

from __future__ import annotations

import functools
import math
import random

import pytest

pytest.importorskip("PIL")

from tessellate.core.overlay import landing as ld  # noqa: E402
from tessellate.core.overlay.engine import Engine, Monitor, Perch  # noqa: E402
from tessellate.core.overlay.sprites import IDLE_COUNT, SpriteSet  # noqa: E402

STEP = 1 / 60
FLOOR = 1040
#: The most a drawn row may stand off the line after the touch, px at 96 dpi (a turning outline between whole pixels).
GAP = 3
TILTS = ((0.0, 0.0), (0.5, 1.0), (-0.5, 1.0), (1.2, 2.0), (-1.2, -3.0), (2.6, 3.0), (-2.6, 3.0), (3.0, 2.0))
GAITS = ("walk", "float")


@functools.lru_cache(maxsize=None)
def sprites(look: str, dpi: int):
    s = SpriteSet(look)
    return s, s.metrics(dpi)


def make(gait: str, look: str = "masculine", dpi: int = 96, seed: int = 3, reduced: bool = False):
    s, metrics = sprites(look, dpi)
    size = s.size(dpi)
    e = Engine(size, [Monitor((0, 0, 1920, FLOOR), dpi)], rng=random.Random(seed), gait=gait, reduced=reduced,
               hang_top=s.top_share("hang"), idle_frames=IDLE_COUNT, home=(900, FLOOR - size[1]))
    e.set_metrics(metrics)
    e.climb_ready = e.big_ready = e.trip_ready = math.inf
    return e, s


class Watch:
    """Ticks an engine and keeps, for each tick, `(state, drawn angle or None, gap to `line`, down on it)`."""

    def __init__(self, e, s, dpi: int = 96, line: int = FLOOR) -> None:
        self.e, self.s, self.dpi, self.line, self.t, self.rows = e, s, dpi, line, 1.0, []
        e.update(self.t)

    def bottom(self, out) -> int:
        if out.angle is not None:
            f = self.s.spun_at(out.angle, self.dpi, out.flip)
        else:
            f = self.s.posed(out.frame, self.dpi, out.flip, out.pose, None) if out.pose else self.s.frame(out.frame, self.dpi, out.flip)
        return out.y - f.pad_y + f.box[3]

    def tick(self, event=None):
        self.t += STEP
        out = self.e.update(self.t, None, event) if event else self.e.update(self.t)
        self.rows.append((self.e.state, out.angle, self.line - self.bottom(out), self.e.grounded))
        return out

    def run(self, secs: float, until=lambda e: False) -> None:
        for _ in range(int(secs / STEP)):
            self.tick()
            if until(self.e):
                return


def fall(gait: str, tilt: float, spin: float, height: float = 300, vx: float = 0.0, dpi: int = 96, look: str = "masculine", seed: int = 3):
    """Let go `height` px (at 96 dpi) up, tilted and spinning, until half a second after it is up again."""
    e, s = make(gait, look, dpi, seed)
    k = dpi / 96
    e.x, e.y = 800.0, FLOOR - e.size[1] - height * k
    w = Watch(e, s, dpi)
    e._start_fly(vx * k, 0.0)
    e.angle, e.omega = tilt, spin
    w.run(8.0, until=lambda en: en.state != "fly")
    assert e.state != "fly", "never came to rest"
    w.run(0.5)
    return w


def after_touch(w: Watch):
    at = next(i for i, r in enumerate(w.rows) if r[3])
    return at, w.rows[at:]


def turns(rows) -> list[float]:
    """The change of drawn angle each tick, degrees."""
    drawn = [r[1] or 0.0 for r in rows]
    return [math.degrees(ld.wrap(b - a)) for a, b in zip(drawn, drawn[1:])]


@pytest.mark.parametrize("gait", GAITS)
@pytest.mark.parametrize("dpi", [96, 192])
def test_a_body_that_has_touched_the_ground_never_leaves_it_or_goes_into_it(gait: str, dpi: int) -> None:
    for i, (tilt, spin) in enumerate(TILTS):
        look, height, vx = ("masculine", "feminine")[i % 2], (60, 200, 350)[i % 3], (0, 400, 1500)[(i // 2) % 3]
        at, rows = after_touch(fall(gait, tilt, spin, height, vx, dpi, look))
        gaps = [r[2] for r in rows]
        assert at > 0
        assert max(gaps) <= GAP * dpi / 96, (look, tilt, height, vx, max(gaps))
        assert min(gaps) >= -dpi / 96, (look, tilt, height, vx, min(gaps))


@pytest.mark.parametrize("gait", GAITS)
def test_it_turns_the_short_way_in_one_move_to_its_side_and_one_back_up(gait: str) -> None:
    for tilt, spin in TILTS:
        w = fall(gait, tilt, spin)
        at, _rows = after_touch(w)
        rows = w.rows[at:]
        touched = ld.wrap(rows[0][1] or 0.0)
        steps = [s for s in turns(rows) if abs(s) > 0.6]  # over the half degree the picture is rounded to
        flips = sum((a > 0) != (b > 0) for a, b in zip(steps, steps[1:]))
        assert flips <= (1 if w.e.outcome != "feet" else 0), (tilt, spin, flips)  # down, then up: one change of direction at most
        need = abs(math.degrees(touched))
        if w.e.outcome != "feet":  # to the nearer side first, then up
            need = abs(math.degrees(ld.wrap(touched - math.copysign(ld.QUARTER, touched)))) + 90.0
        # what it is still turning by at the touch may carry it over its head: under 10 degrees (`landing.CARRY`)
        assert sum(abs(s) for s in turns(rows)) <= need + 25.0, (tilt, spin)


@pytest.mark.parametrize("gait", GAITS)
def test_it_is_up_soon_after_the_touch(gait: str) -> None:
    for tilt, spin in TILTS:
        at, rows = after_touch(fall(gait, tilt, spin))
        flying = sum(r[0] == "fly" for r in rows) * STEP
        upright = max((i for i, r in enumerate(rows) if abs(ld.wrap(r[1] or 0.0)) > math.radians(2)), default=-1) + 1
        lay = max((abs(ld.wrap(r[1] or 0.0)) for r in rows), default=0.0) > 1.2
        assert upright * STEP <= (2.6 if lay else 0.55), (tilt, spin, upright * STEP)
        assert flying <= (2.7 if lay else 0.65), (tilt, spin, flying)


@pytest.mark.parametrize("gait", GAITS)
def test_a_flail_or_a_ceiling_bonk_ends_at_the_touch(gait: str) -> None:
    """The startled hop a hit on the ceiling shows has its legs drawn up: kept on at the floor it stood 15 px over it."""
    e, s = make(gait)
    e.x, e.y = 800.0, FLOOR - e.size[1] - 60.0
    w = Watch(e, s)
    e._start_fly(0.0, 0.0)
    e.laid, e.bonk_until = True, w.t + 5.0
    w.run(4.0, until=lambda en: en.state != "fly")
    assert max(r[2] for r in after_touch(w)[1]) <= GAP


@pytest.mark.parametrize("gait", GAITS)
@pytest.mark.parametrize("before", ["fly", "fall", "leap"])
def test_a_click_on_a_falling_figure_does_not_leave_it_in_the_air(gait: str, before: str) -> None:
    e, s = make(gait)
    e.x, e.y = 800.0, 300.0
    w = Watch(e, s)
    e._start_fly(200.0, 0.0)
    e.angle, e.omega = 1.2, 2.0
    if before != "fly":
        e.target = Perch(9, 400, 700, 1200)
        e.angle = e.omega = 0.0
        e._enter(before, w.t)
        e.state_until = w.t + 9.0
    else:
        w.run(0.2)
    tilt = e.angle
    px, py = int(e.x + e.size[0] / 2), int(e.y + e.size[1] / 2)
    first = w.tick(("down", px, py))
    if before == "fly":  # taken hold of as it is drawn, not snapped upright
        assert abs(ld.wrap(first.angle - tilt)) < math.radians(12)
    w.run(0.1)
    w.tick(("up", px, py))
    w.run(5.0, until=lambda en: en.state not in ("fly", "fall", "leap", "pressed", "hop"))
    w.run(0.6)
    assert max(r[2] for r in w.rows[-20:]) <= GAP and min(r[2] for r in w.rows[-20:]) >= -5  # her tail hangs under the line


@pytest.mark.parametrize("gait", GAITS)
def test_dropped_by_the_pointer_mid_turn_it_still_lands_on_its_feet(gait: str) -> None:
    e, s = make(gait)
    e.x, e.y = 800.0, 300.0
    w = Watch(e, s)
    e._start_fly(200.0, 0.0)
    e.angle, e.omega = 1.4, 3.0
    w.run(0.2)
    px, py = int(e.x + e.size[0] / 2), int(e.y + e.size[1] / 2)
    w.tick(("down", px, py))
    for i in range(1, 30):  # a carry, held still at its end so that it is a drop and not a throw
        w.tick(("move", px + min(i, 12) * 3, py))
        drawn = w.rows[-1][1]
        assert i < 22 or drawn is None, "still turned after a third of a second in the hand"
    w.tick(("up", px + 36, py))
    w.run(5.0, until=lambda en: en.state in ("stand", "land"))
    assert e.state in ("stand", "land")
    down = [r for r in w.rows if r[0] in ("stand", "land")]
    assert max(abs(r[1] or 0.0) for r in w.rows[40:]) < 0.06 and abs(down[-1][2]) <= GAP


@pytest.mark.parametrize("gait", GAITS)
def test_let_go_upside_down_it_goes_on_from_there(gait: str) -> None:
    e, s = make(gait)
    e.x, e.y = 800.0, 400.0
    w = Watch(e, s)
    e._start_fly(0.0, 0.0)
    e.state, e.angle, e.omega = "held", math.pi, 0.0
    e._start_fall(0.0)
    assert e.state == "fly" and abs(e.angle) == pytest.approx(math.pi)
    w.run(8.0, until=lambda en: en.state != "fly")
    _at, rows = after_touch(w)
    assert max(abs(s) for s in turns(rows)) < 12 and max(r[2] for r in rows) <= GAP


def test_off_the_end_of_a_window_it_lands_on_the_line_below() -> None:
    for gait in GAITS:
        e, s = make(gait)
        e.windows = [Perch(1, 400, 500, 900)]
        e.perch = e.windows[0]
        e.x, e.y = 870.0, 500.0 - e.size[1]
        w = Watch(e, s)
        e._leave_perch(w.t, hop=False)
        w.run(4.0, until=lambda en: en.state in ("stand", "land"))
        assert e.state in ("stand", "land") and e.perch is None
        w.run(0.1)
        assert abs(w.rows[-1][2]) <= GAP, (gait, w.rows[-1])


def test_at_the_side_of_the_screen_it_turns_where_it_is_and_stays_on_the_ground() -> None:
    """Down against the wall: the body turns about its foot, so the wall holds it in and the floor holds it up."""
    for x in (0.0, 1920.0):
        for tilt, spin in TILTS:
            e, s = make("walk")
            e.x, e.y = min(x, 1920.0 - e.size[0]), 500.0
            w = Watch(e, s)
            e._start_fly(0.0, 0.0)
            e.angle, e.omega = tilt, spin
            for _ in range(500):
                out = w.tick()
                if out.angle is not None:
                    f = s.spun_at(out.angle, 96, out.flip)
                    assert out.x - f.pad_x + f.box[0] >= -1 and out.x - f.pad_x + f.box[2] <= 1921, (x, tilt)
                if e.state != "fly":
                    break
            assert max(r[2] for r in after_touch(w)[1]) <= GAP, (x, tilt)


@pytest.mark.parametrize("gait", GAITS)
def test_with_reduced_motion_it_is_put_on_the_ground_at_once(gait: str) -> None:
    e, s = make(gait, reduced=True)
    e.x, e.y = 800.0, 200.0
    w = Watch(e, s)
    e._drop(w.t)
    w.tick()
    assert e.state == "sit" and abs(w.rows[-1][2]) <= GAP
    assert all(r[1] is None for r in w.rows)
