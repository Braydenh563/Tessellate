"""A face at rest breathes, sways and blinks without the page's own thread at work at every frame (L-general-12901).

One small mark on the dashboard took a quarter of the thread in a large window, and every press waited behind it. Its
loops are now moved in slow steps by one clock (frontend/js/avatars-pace.js); the drawing and its timing are the sheet's.
Measured in a browser by tests/_face_pace.js, one page with that file beside one without.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(scope="module")
def seen() -> dict:
    env = {**os.environ, "ROOT": str(ROOT)}
    env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
    env["NODE_PATH"] = os.pathsep.join(filter(None, [env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
    done = browser_run(["node", str(ROOT / "tests" / "_face_pace.js")], env=env, capture_output=True, text=True, timeout=90)
    if "Cannot find module 'playwright'" in done.stderr:
        pytest.skip("needs playwright")
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_a_resting_face_asks_for_a_fraction_of_the_work(seen):
    assert seen["plain"]["resting"] > 60, "the sheet's loops did not run, so there is nothing to compare"
    assert seen["paced"]["resting"] * 2 < seen["plain"]["resting"], seen
    assert seen["paced"]["resting"] > 5, "it stopped altogether"


def test_each_loop_is_where_the_sheets_clock_would_have_it(seen):
    """Breathing and swaying lag by a step at the most; the lid rests at the end of its blink, where it looks the same."""
    paced = {name: (state, at) for name, state, at in seen["paced"]["behind"]}
    breathing, swaying, lid = paced["atl-breathe"], paced["atl-sway"], paced["atl-lid-blink"]
    assert breathing == swaying and breathing[0] == "paused"
    assert breathing[1] > 2800, "about 3.4 s after it was drawn"
    #: 39.6% of a 9 s loop that began 1.2 s in: the frame where the lid is up again.
    assert 2350 < lid[1] < 2500, paced


def test_nothing_runs_for_a_face_that_is_not_there_or_out_of_sight(seen):
    assert seen["paced"]["gone"] <= 1 and seen["paced"]["scrolledAway"] <= 2, seen
    assert seen["paced"]["back"] > 3 and seen["paced"]["scrolledBack"] > 3, "it came back to life in sight"
    assert seen["plain"]["scrolledAway"] > 30, "without the pace a face out of sight still costs"


@pytest.mark.parametrize("how", ["atl-off", "nm-buddy-dragging", "nm-board-held", "locked"])
def test_what_holds_a_face_still_holds_these_loops_too(seen, how):
    """A paused loop no longer hears the sheet's own hold, and the step went on moving it behind the lock."""
    for page in ("plain", "paced"):
        held = seen[page]["held"][how]
        assert held["moved"] == 0, (page, held)
        assert held["jumped"] < 400, f"it goes on from where it was: {page} {held}"
        assert held["after"] > 300, f"it did not start again: {page} {held}"


def test_reduced_motion_still_stops_every_loop(seen):
    assert seen["paced"]["reduced"] == 0
