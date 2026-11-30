"""L-general-92: a throw into the corner wedges under the bar only where it can hang.

Measured (throwsettle1402.js, 1280x720, Notes, Atlas, up-right fast): the
flight wedged at x 1216 under the top bar, where the bar's buttons (1186 to
1265) leave no room to hang, so the landing fell 555px to the floor at x 1120
(far15 439, 1 of 7 throws). The throw's world now says whether each end of the
bar has room (`wedge`, measured at the release); without it the throw splats
on the side and slides down it, as a lower corner throw does.
"""

from __future__ import annotations

from tests.test_companion_throw_smooth import AV, THROW, _MANY, _fn, _many, needs_node


@needs_node
def test_a_corner_throw_wedges_only_where_the_bar_has_room() -> None:
    got = _many(
        "{ room: many(16, 600, 150, 2.3, -0.6), none: many(16, 600, 150, 2.3, -0.6, { ...W, wedge: { l: false, r: false } }) }"
    )
    wedged = [r for r in got["room"] if r["kind"] == "corner" and r["y"] < 100]
    assert wedged, [(r["aim"], r["kind"], r["y"]) for r in got["room"]]
    corner = [r for r in got["none"] if r["kind"] == "corner"]
    assert corner, [(r["aim"], r["kind"]) for r in got["none"]]
    # No room: never left under the bar; down the side to the floor.
    assert all(r["y"] > 600 and r["x"] in (0, 1376) for r in corner), corner


def test_the_world_measures_room_to_hang_at_each_end_of_the_bar() -> None:
    world = _fn(AV, "nameMarkBuddyWorld")
    assert "wedge: { l: room(0), r: room(innerWidth - NMB_W) }" in world
    assert 'nameMarkBuddyHits(x, hang, "hang", obstacles)' in world
    assert "world.wedge?.[side] !== false" in _fn(THROW, "companionThrowSide")


@needs_node
def test_a_ledge_is_only_the_stretches_of_its_edge_it_can_stand_on() -> None:
    import json
    import subprocess

    script = "\n".join(
        [
            "const NMB_W = 64, NMB_H = 92, NMB_FEET = 90, NMB_SEAT = 60;",
            "const nameMarkBuddyYoursObstacles = (all) => all;",
            # A plain body box for the stand and the tucked seat.
            "const nameMarkBuddyHits = (x, y, pose, obs) => obs.some((b) => x + 59 > b.left && x + 5 < b.right && y + 80 > b.top && y < b.bottom);",
            _fn(AV, "nameMarkBuddyLedgeRuns").replace("NMB_LEDGE_STEP", "8"),
            # A 600px card edge at y 500 with a button sat on it at x 200 to 300.
            "const runs = nameMarkBuddyLedgeRuns({ left: 0, right: 600, y: 500 }, [{ left: 200, right: 300, top: 460, bottom: 496 }]);",
            "console.log(JSON.stringify(runs));",
        ]
    )
    runs = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert len(runs) == 2, runs
    assert runs[0]["left"] == -32 and runs[0]["right"] < 200 - 59 and runs[1]["left"] > 300 - 5 and runs[1]["right"] == 568, runs
    # Fully covered: no ledge at all, so a flight passes it by.
    script2 = script.replace("[{ left: 200, right: 300, top: 460, bottom: 496 }]", "[{ left: -100, right: 700, top: 460, bottom: 496 }]")
    assert json.loads(subprocess.run(["node", "-e", script2], capture_output=True, text=True, check=True).stdout) == []
