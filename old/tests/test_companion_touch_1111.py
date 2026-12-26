"""The in-app companion's touch on its feet (E6, the same ask as the desk's `tests/test_overlay_touch_1111.py`): soft, a
stumble by how hard it came down. (A hard landing rolled once, a full extra turn on the ground: gone with L-general-3301, a
landing turns the short way.) Seeded node runs of the pure flight over the real JS, a fixed 16 ms clock."""

from __future__ import annotations

import pytest


from tests.test_companion_landing_1683k import needs_node, run as _run

EXTRA = r"""
function touchOne(seed) {
  const rand = companionThrowRng(seed * 7919 + 1);
  const vx = (rand() * 2 - 1) * 3.2, vy = (rand() * 2 - 1) * 3.2;
  const x = 100 + rand() * 1100, y = 150 + rand() * 500;
  const k = nameMarkBuddyThrowFeel([rand(), rand(), rand()], Math.hypot(vx, vy));
  k.ms = 2000;
  let s = { x, y, vx, vy, rot: 0, t: 0, on: null, rest: false, tried: {} };
  let steps = 0;
  while (!s.rest && steps < 400) {
    s = companionThrowStep(s, 16, W, k, nameMarkBuddyFlightStep, rand);
    steps += 1;
  }
  return { touch: s.touch || "", lie: s.lie || 0, rest: s.rest, rot: s.rot };
}
"""


def sweep(n: int = 800):
    return _run(f"(() => {{ {EXTRA}; const o = []; for (let i = 1; i <= {n}; i += 1) o.push(touchOne(i)); return o; }})()")


@needs_node
def test_the_touch_is_set_by_how_hard_it_came_down() -> None:
    out = _run("[0.5, 1.09, 1.11, 1.69, 1.71, 2.3].map((v) => companionThrowLand.touchOf(v))")
    assert out == ["soft", "soft", "stumble", "stumble", "stumble", "stumble"]


@needs_node
def test_a_seeded_sweep_shows_both_and_every_one_comes_to_rest_upright() -> None:
    rows = sweep()
    on_feet = [r for r in rows if not r["lie"] and r["touch"]]
    kinds = {k: sum(1 for r in on_feet if r["touch"] == k) for k in ("soft", "stumble")}
    assert min(kinds.values()) >= 8, kinds
    assert all(r["rest"] and abs(r["rot"]) < 1.5 for r in rows)


@needs_node
def test_a_stumble_shuffles_on_and_a_soft_touch_does_not() -> None:
    # The same landing either side of the line (`came`): a sweep's rows also differ in how fast they slid in, and a body
    # that rocks on to its feet goes with that turn.
    out = _run(
        "[1.0, 1.2].map((came) => { const k = nameMarkBuddyThrowFeel([0.5, 0.5, 0.9], 1.0); k.ms = 3000;"
        " let s = { x: 600, y: 780, vx: 0.4, vy: 0, rot: 0, t: 0, on: 'floor', rest: false, tried: {}, came }; let lean = 0;"
        " for (let i = 0; i < 300 && !s.rest; i += 1) { s = nameMarkBuddyFlightStep(s, 16, W, k); lean = Math.max(lean, s.rot); }"
        " return { dx: s.x - 600, lean, touch: s.touch, rest: s.rest, rot: s.rot }; })"
    )
    soft, stumble = out
    assert (soft["touch"], stumble["touch"]) == ("soft", "stumble")
    assert stumble["dx"] > soft["dx"] + 5 and soft["lean"] < 0.5 and 4 < stumble["lean"] < 6
    assert all(r["rest"] and abs(r["rot"]) < 1 for r in out)


@needs_node
def test_a_soft_bounce_off_a_side_is_pressed_flat_about_that_side() -> None:
    out = _run(
        "(() => { const k = nameMarkBuddyThrowFeel([0.5, 0.5, 0.9], 1.0); k.ms = 3000; const seen = [];"
        " for (const [x, vx] of [[20, -1.2], [1360, 1.2], [700, 0.3]]) {"
        "   let s = { x, y: 300, vx, vy: 0, rot: 0, t: 0, on: null, rest: false, tried: {} }; let bumps = [];"
        "   for (let i = 0; i < 30; i += 1) { s = nameMarkBuddyFlightStep(s, 16, W, k); if (s.bump) bumps.push(s.bump); }"
        "   seen.push(bumps); }"
        " return { seen, left: companionThrowLand.edgeFrames(-1, -1.2), right: companionThrowLand.edgeFrames(1, 1.2), slow: companionThrowLand.edgeFrames(1, 0.07) }; })()"
    )
    left, right, middle = out["seen"]
    assert len(left) == 1 and left[0] < 0 and len(right) == 1 and right[0] > 0 and middle == []
    # kept against the wall by a shift of half what it is narrowed by (an origin at the wall swung a turned body about it,
    # L-general-3301), narrower and a little taller, back to whole; a faster hit presses harder
    assert [f["translate"] for f in out["left"]["frames"]] == ["0px 0px", "-5.1px 0px", "0px 0px"]
    assert [f["translate"] for f in out["right"]["frames"]] == ["0px 0px", "5.1px 0px", "0px 0px"]
    assert out["left"]["frames"][0]["scale"] == out["left"]["frames"][2]["scale"] == "1 1"
    w, h = (float(v) for v in out["left"]["frames"][1]["scale"].split())
    assert w == pytest.approx(0.84) and h == pytest.approx(1.08) and out["left"]["ms"] == 180
    assert float(out["slow"]["frames"][1]["scale"].split()[0]) > w


def test_the_frame_loop_squashes_a_bounce_but_leaves_a_stick_to_its_own_squash() -> None:
    from tests.test_companion_throw_fates import THROW

    assert "if (bump && !s.splat && char && typeof char.animate === \"function\")" in THROW
    assert "companionThrowLand.edgeFrames(bump, bump)" in THROW
