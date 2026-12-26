"""Source text: only the last test reads a file (`frontend/companion-catalogue.json`, which names the desk acts as built, a claim no run of the engine can show); the rest drive the engine with a fixed clock.
L-ui-modernisation-287: the desk companion's last three in-app acts. `move.afield`: out for a while, as the app's house cat
(`NMB_MIND.move`'s "afield", companion-menu.js): after three minutes with no input, at most every fifteen, it walks off the
nearer side, is unseen for 90 seconds to four minutes and a third (`afield_for`, the app's `awayFor`), and comes back in by
that side and walks home. `pos.cross_legged` and `pos.edge_dangle` name the desk acts that draw them (`meditate`, `dangle`).
A fixed clock and seeded randomness; real Windows and X11 are unverified."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tessellate.core.overlay import engine_afield as af
from tessellate.core.overlay import travel as tv
from tests.test_overlay_ride_1670 import AREA, make

ROOT = Path(__file__).resolve().parents[1]
TICK = 0.25


def walk_idle(e, t: float, until: float) -> tuple[float, list[tuple[float, float, float, int | None, bool, float]]]:
    """No input from `t` to `until`: (time, x, alpha, wake ms, out, home) each tick."""
    seen = []
    while t < until:
        t += TICK
        out = e.update(t)
        seen.append((t, e.x, out.alpha, out.wake_ms, e.afield_until is not None, e.home_x))
    return t, seen


def roaming(seed: int = 3, gait: str = "walk"):
    e, _s = make("masculine", gait, seed)
    e.roam = True
    e.update(1.0)
    return e


@pytest.mark.parametrize("seed", (1, 2, 3))
def test_out_after_three_quiet_minutes_unseen_a_while_and_back_by_the_same_side(seed: int) -> None:
    e = roaming(seed)
    home = e.home_x
    t, before = walk_idle(e, 1.0, af.AFIELD_IDLE - 5)
    assert e.afields == 0 and not any(row[4] for row in before), "never out before three quiet minutes"
    t, seen = walk_idle(e, t, 590.0)
    assert e.afields == 1, "out once, and not again within fifteen minutes"
    gone = [row for row in seen if row[4]]
    i0, i1 = seen.index(gone[0]), seen.index(gone[-1])
    assert all(row[4] for row in seen[i0:i1 + 1]), "one stretch out"
    unseen = [row for row in gone if row[2] == 0.0]
    away = unseen[-1][0] - unseen[0][0]
    assert af.AFIELD_BASE - 1 <= away <= af.AFIELD_BASE + af.AFIELD_TIRED + af.AFIELD_JITTER + 1, away
    edges = {round(tv.edge_x(s, AREA, e.size[0])) for s in (-1, 1)}
    assert {round(row[1]) for row in unseen} <= edges and len({round(row[1]) for row in gone}) == 1, "out and back by the side it left by"
    # Nothing is drawn while it is out: a tick every two seconds, not sixty a second, till the last second before it comes in.
    assert all(row[0] >= unseen[-1][0] - 1.5 for row in unseen if row[3] is not None and row[3] < 1000)
    after = seen[i1 + 1:]
    assert after and after[0][2] > 0.0
    # Read as it gets there, not 20 s later: once home it may set off again on its own (seed 1 does since the rare acts'
    # odds moved in 49c062c1ca). Every tick on the way is drawn and a step long, so it walks and is not whisked home.
    back = next(i for i, row in enumerate(after) if abs(row[1] - row[5]) <= 1)
    assert after[back][0] <= after[0][0] + 20, "back home within twenty seconds"
    walked = [gone[-1], *after[: back + 1]]
    assert all(row[2] == 1.0 for row in walked[1:]), "seen all the way home"
    assert max(abs(b[1] - a[1]) for a, b in zip(walked, walked[1:])) <= 30, "back home on foot"
    assert home is not None


def test_input_keeps_it_in() -> None:
    e = roaming()
    t = 1.0
    while t < 500:
        t += TICK
        e.update(t, event=("move", 300, 300) if int(t) % 60 == 0 else None)
        e.last_active = t if int(t) % 60 == 0 else e.last_active
    assert e.afields == 0


@pytest.mark.parametrize("off", ("reduced", "afield_on", "roam"))
def test_not_out_under_reduced_motion_or_with_it_off(off: str) -> None:
    e = roaming()
    if off == "reduced":
        e.reduced = True
    else:
        setattr(e, off, False)
    walk_idle(e, 1.0, 590.0)
    assert e.afields == 0


def test_a_request_calls_it_back_at_once() -> None:
    e = roaming(2)
    t = 1.0
    while e.afield_until is None and t < 590:
        t += TICK
        e.update(t)
    assert e.afield_until is not None
    t += 5
    assert e.update(t).alpha == 0.0
    assert e.command("wave", t)
    assert e.afield_until is None and e.update(t + TICK).alpha == 1.0


def test_the_catalogue_names_the_desk_side() -> None:
    entries = {e["id"]: e for e in json.loads((ROOT / "frontend" / "companion-catalogue.json").read_text(encoding="utf-8"))["entries"]}
    assert entries["move.afield"]["desk"]["s"] == "built"
    assert entries["pos.cross_legged"]["desk"]["names"] == ["acts:meditate"]
    assert entries["pos.edge_dangle"]["desk"]["names"] == ["acts:dangle"]
