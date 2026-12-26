"""How the in-app companion meets the ground (L-general-3301, the desk companion's report of 2026-12-22 and the same motion
in the app: it reached the ground turned wrongly and hung or sank before it righted itself).

Seeded node runs of the real flight, 16 ms steps, no clock read. The gap is taken with the figure's outline as it was read
off its drawn pixels every 10 degrees (`OUTLINE`, half the steps of the script's own table, so the table is checked too).
The same 400 throws before and after (before, turned about its feet, as the stylesheet had it): up to 113 px into the floor
and turned up to 360 degrees on it, by 8 degrees and more a step the long way; now 4 px at worst and one turn the short way."""

from __future__ import annotations

import json
import math
import re

import pytest

from tests.test_companion_landing_1683k import needs_node, run
from tests.test_companion_throw_fates import CSS, THROW, _fn

#: How much further down than upright the drawn figure reaches, turned 0, 10 ... 350 degrees about the middle of its box (px).
OUTLINE = {
    "me": [0, 0, 0, -1, -4, -7, -12, -13, -11, -7, -3, 2, 8, 13, 16, 17, 17, 16, 12, 16, 17, 17, 16, 13, 8, 2, -3, -7, -11, -13, -12, -7, -4, -1, 0, 0],
    "atlas": [0, 3, 4, 3, 1, 3, 3, 1, -2, -7, -8, -4, -1, 0, 2, 4, 4, 3, 0, 4, 5, 4, 3, -1, -5, -12, -13, -11, -6, -2, 0, 2, 2, 1, -1, -1],
}
WORLDS = {
    "floor": "[]",
    "ledges": "[{ left: 200, right: 520, y: 420 }, { left: 700, right: 1150, y: 560 }]",
    # A panel against the window's side: its edge runs 24 px past it, as the page's own do (`nameMarkBuddyWorld`).
    "sides": "[{ left: W.left - 24, right: 330, y: 300 }, { left: 700, right: W.right + 24, y: 420 }, { left: W.left - 24, right: W.right + 24, y: 560 }]",
}
FALLS = r"""((of, ledges) => { const out = [];
  for (let seed = 1; seed <= 200; seed += 1) {
    const rand = companionThrowRng(seed * 7919 + 1);
    const pick = (list) => list[Math.floor(rand() * list.length)];
    const [v, a] = [pick([0.3, 0.9, 1.6, 2.3]), rand() * 2 * Math.PI];
    const k = nameMarkBuddyThrowFeel([rand(), rand(), rand()], v);
    k.ms = 2000;
    const world = { ...W, of, ledges };
    let s = { x: 100 + rand() * 1100, y: 100 + rand() * 600, vx: v * Math.cos(a), vy: v * Math.sin(a), rot: rand() * 360 - 180, t: 0, on: null,
      rest: false, tried: {}, aim: "near", arrive: pick(["catch", "slide", "tumble"]) };
    const path = [];
    while (!s.rest && path.length < 900) {
      s = companionThrowStep(s, 16, world, k, nameMarkBuddyFlightStep, rand);
      const line = s.on ? (s.on === "floor" ? world.floor : s.on.y) : null;
      path.push([s.t, s.rot, s.y + (s.sink || 0), line, s.lie || 0, s.fate ? s.fate.kind : "", s.x]);
    }
    out.push({ seed, path, rest: s.rest, floor: world.floor });
  }
  return out; })"""


def _outline(kind: str, rot: float) -> float:
    at = (rot % 360) / 10
    i = math.floor(at) % 36
    return OUTLINE[kind][i] + (OUTLINE[kind][(i + 1) % 36] - OUTLINE[kind][i]) * (at - math.floor(at))


def _wrap(a: float) -> float:
    return (a + 180) % 360 - 180


def _landings(row: dict) -> list[list[list]]:
    """The stretches of a flight spent on one surface."""
    out: list[list[list]] = []
    line = None
    for step in row["path"]:
        if step[3] is not None and step[3] != line:
            out.append([])
        line = step[3]
        if line is not None:
            out[-1].append(step)
    return out


@pytest.fixture(scope="module")
def falls() -> dict[tuple[str, str], list[dict]]:
    return {(kind, name): run(f"{FALLS}({json.dumps(kind)}, {ledges})") for kind in OUTLINE for name, ledges in WORLDS.items()}


@needs_node
def test_it_is_on_the_ground_from_the_touch_on_at_every_angle(falls) -> None:
    for (kind, name), rows in falls.items():
        gaps = [(line - y - _outline(kind, rot), r["seed"], t, rot) for r in rows for t, rot, y, line, *_ in r["path"] if line is not None]
        assert len(gaps) > 5000
        assert max(gaps)[0] <= 4 and min(gaps)[0] >= -4, (kind, name, max(gaps), min(gaps))


@needs_node
def test_nothing_goes_into_the_floor_on_the_way_down_or_after_a_bounce(falls) -> None:
    for (kind, name), rows in falls.items():
        deep = max((y + _outline(kind, rot) - r["floor"], r["seed"], t) for r in rows for t, rot, y, *_ in r["path"])
        assert deep[0] <= 5, (kind, name, deep)


@needs_node
def test_a_landing_turns_once_down_and_once_up_the_short_way(falls) -> None:
    for (kind, name), rows in falls.items():
        seen = 0
        for r in rows:
            for steps in _landings(r):
                rots = [s[1] for s in steps]
                turns = [_wrap(b - a) for a, b in zip(rots, rots[1:])]
                lie = steps[-1][4]
                start = _wrap(rots[0])
                # Past the lean of a stumble (5 degrees) it only closes on where it goes: its side, then upright.
                need = abs(_wrap(start - lie)) + (90 if lie else 0)
                assert sum(abs(d) for d in turns) <= need + 11, (kind, name, r["seed"], start, lie, rots)
                assert max((abs(d) for d in turns), default=0) <= 14, (kind, name, r["seed"])
                assert abs(_wrap(start - lie)) <= 180
                seen += bool(lie)
        assert seen >= 50, (kind, name, seen)


@needs_node
def test_it_is_up_again_within_two_and_a_half_seconds_of_the_touch(falls) -> None:
    for (kind, name), rows in falls.items():
        for r in rows:
            assert r["rest"], (kind, name, r["seed"])
            for steps in _landings(r):
                if steps[-1] is not r["path"][-1] or r["path"][-1][5] not in ("floor", "ledge"):
                    continue  # it slid off the end, or its hands caught the edge
                tilted = [s[0] for s in steps if abs(_wrap(s[1])) > 1]
                assert abs(_wrap(steps[-1][1])) < 1
                assert not tilted or tilted[-1] - steps[0][0] <= 2500, (kind, name, r["seed"], tilted[-1] - steps[0][0])


@needs_node
def test_a_slide_never_waits_for_an_end_it_cannot_reach(falls) -> None:
    """A slide went on to the ledge's nearer end with no limit. Past the window's side that end is never reached: the wall
    held it there, in the air's pose, until the flight's 14.4 s cap (throwsettle1402.js, "up-left fast" at 1280x720)."""
    for (kind, name), rows in falls.items():
        for r in rows:
            for steps in _landings(r):
                run_ = still = 0
                for a, b in zip(steps, steps[1:]):
                    still = still + 1 if a[6] == b[6] and a[1] == b[1] else 0
                    run_ = max(run_, still)
                assert run_ * 16 <= 1500, (kind, name, r["seed"], run_ * 16)
                assert steps[-1][0] - steps[0][0] <= 3000, (kind, name, r["seed"], steps[-1][0] - steps[0][0])


def test_the_drawn_turn_is_the_written_one() -> None:
    """The page eased `rotate` on the figure (companion-travel-lazy.css): a turn written every frame was drawn up to 180
    degrees behind, and went on for half a second after the landing. In flight there is no easing, and the turn is about
    the middle of the box, where the outline is measured from."""
    rule = re.search(r"#nm-buddy\.nmb-flight\[data-pose\] \.nm-buddy-char \{([^}]*)\}", CSS).group(1)
    assert "transform-origin: 50% 50%" in rule and "transition: none" in rule
    throw = _fn(THROW, "nameMarkBuddyThrow")
    assert 'buddy.classList.add("nm-buddy-dragging", "nmb-flight")' in throw
    stop = throw[throw.index("stop() {") : throw.index("const frame = (now) =>")]
    assert '"nmb-flight"' in stop
    # Taken hold of while turned: one turn upright about the same middle, and none of the stylesheet's on top.
    assert stop.index('char.style.transition = "none"') < stop.index("char.animate(")
    assert 'transformOrigin: ["50% 50%", "50% 50%"]' in stop
    assert '"nmb-flight"' in _fn(THROW, "companionThrowClimb"), "hung by its hands it turns about them again"


@needs_node
def test_a_squash_keeps_the_lowest_point_down() -> None:
    upright, lying = run("[companionThrowLand.squash(0, 2, 'me'), companionThrowLand.squash(90, 2, 'me')]")
    # 18 percent flatter, 46 px over the ground upright and 39 on its side: down by what that takes off.
    assert upright["scale"][1] == "1.18 0.8200000000000001" or upright["scale"][1].startswith("1.18 0.82")
    assert upright["translate"][1] == "0px 8.3px"
    assert lying["scale"][1].startswith("0.82") and lying["translate"][1] == "0px 7.0px"
