"""Source text: the in-app wiring (listeners, one-line guards) is read from the files; the timers themselves are counted by running the functions.
L-general-1103 part 2: both figures pause their timers when the page is hidden or the person is typing.
In-app: the real atlas-motion and atlas-micro functions run in node with a fixed clock. Desk overlay: the engine and the
runner run headless on the Pillow frames with a fixed clock (nothing here ran on Windows)."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

BLINK = r"""
const src = require("fs").readFileSync(process.argv[1], "utf8");
const a = src.indexOf("const ATLAS_BLINK_TYPING_MS");
const b = src.indexOf("atlasState.blinkTimer = setTimeout(atlasBlinkTick, 3400", a);
const body = src.slice(a, src.indexOf("}\n", b) + 2);
const spec = JSON.parse(process.argv[2]);
let now = 1_000_000, timers = [];
const ctx = {
  Date: { now: () => now }, document: { hidden: spec.hidden, querySelectorAll: () => [], body: { classList: { contains: () => false } } },
  nmb: { keyAt: now - spec.ago }, atlasState: { blinkTimer: 0 }, setTimeout: (fn, ms) => (timers.push(ms), 7), Math, performance: { now: () => 0 },
  atlasBlinkMay: () => false, atlasBlink: Object.assign(() => {}, { vitals: () => ({ gap: 1 }) }),
};
new Function(...Object.keys(ctx), body + "\natlasBlinkTick(); return 0;")(...Object.values(ctx));
console.log(JSON.stringify({ timers }));
"""


def _blink(hidden: bool, ago: int) -> list[int]:
    out = subprocess.run(["node", "-e", BLINK, str(ROOT / "frontend/js/atlas-motion.js"), json.dumps({"hidden": hidden, "ago": ago})], capture_output=True, text=True, check=True).stdout
    return json.loads(out)["timers"]


@node
def test_a_hidden_page_runs_no_blink_and_arms_nothing():
    assert _blink(True, 99999) == []


@node
def test_typing_makes_the_blink_wait_once_for_the_quiet_not_poll_every_600ms():
    assert _blink(False, 100) == [2416]
    assert _blink(False, 2000) == [516]
    assert _blink(False, 99999) == []  # quiet and no figure drawn: nothing to wait for


MICRO = r"""
const src = process.argv[1];
let timers = 0;
global.window = global;
global.document = { hidden: process.argv[2] === "1", querySelector: () => ({ classList: { contains: () => false }, dataset: {} }), addEventListener: () => {}, documentElement: { dataset: {} } };
global.nmb = { keyAt: 0, lastInput: 0, afterClean: () => {} };
global.setTimeout = () => (timers++, 7);
global.nameMarkBuddyActOff = () => false;
global.atlasMoodNow = "calm"; global.atlasDriftState = { changedAt: 0 };
new Function(src + "\n;globalThis.__tick = atlasMicroTick;").call(global);
timers = 0; try { __tick(); } catch (e) {}
console.log(JSON.stringify({ afterTick: timers }));
"""


@node
def test_a_hidden_page_runs_no_micro_tick_and_a_visible_one_re_arms():
    from tests._js_scope import unwrapped_whole

    src = unwrapped_whole(ROOT / "frontend/js/atlas-micro.js")

    def run(hidden: str) -> dict:
        out = subprocess.run(["node", "-e", MICRO, src, hidden], capture_output=True, text=True, check=True).stdout
        return json.loads(out)

    assert run("1")["afterTick"] == 0
    assert run("0")["afterTick"] == 1


def test_the_saccade_stops_when_hidden_or_typing_and_the_blink_and_micro_wake_on_return():
    """Source text: the wake-up rides a real visibilitychange across three files' timers; the parked behaviour itself is run in the tests above."""
    motion = (ROOT / "frontend/js/atlas-motion.js").read_text(encoding="utf-8")
    step = motion[motion.index("atlasBlink.saccade.step ="):motion.index("function atlasBlinkStart")]
    assert "return false;" in step.split("nameMarkBuddyBehindCover()")[0].split("const box")[0]
    assert "document.hidden || atlasBlink.typing()) return false;" in step
    assert "atlasBlink.typing()" in (ROOT / "frontend/js/atlas-morph.js").read_text(encoding="utf-8")
    assert "m.timer = document.hidden ? 0 : setTimeout(step, 1000);" in (ROOT / "frontend/js/atlas-morph.js").read_text(encoding="utf-8")
    micro = (ROOT / "frontend/js/atlas-micro.js").read_text(encoding="utf-8")
    assert "if (atlasMicroState.started) window.atlasBlinkStart?.();" in micro
    assert "window.atlasTailCalm?.rest?.stir?.();" in micro  # the dress's parked step wakes with the rest


# --- the desktop overlay --------------------------------------------------------------------------------------------


def _ticks(quiet: bool, secs: float = 120.0) -> int:
    from tests.overlay_sim_1670 import skip_flow
    from tests.test_overlay_ride_1670 import make

    e, _s = make("masculine", "float", 3)
    skip_flow(e)
    e.big_ready = e.trip_ready = e.climb_ready = math.inf
    t, n, out = 0.0, 0, e.update(0.0)
    while t < secs:
        e.quiet = quiet
        t += min(max(0.016, (out.wake_ms or 1000) / 1000.0), 2.0)  # the runner caps a sleep at BUSY_EVERY
        out = e.update(t)
        n += 1
    return n


def test_typing_cuts_the_overlays_draws_to_a_fifth_and_awake_is_unchanged():
    awake, typing = _ticks(False), _ticks(True)
    print("overlay ticks in 120 s: awake", awake, "typing", typing)  # measured: 467 awake, 97 typing (536 typing before)
    assert awake == 467
    assert typing <= awake * 0.25


def test_the_hold_is_only_for_standing_sitting_and_a_spell_and_ends_with_the_typing():
    from tessellate.core.overlay import engine_consts as ec
    from tests.test_overlay_ride_1670 import make

    e, _s = make("masculine", "walk", 3)
    e.update(0.0)
    e.quiet = True
    for state in ("stand", "sit"):
        e.state = state
        assert e._wake(1.0) == ec.POLL_QUIET_MS
    e.state = "walk"
    assert e._wake(1.0) != ec.POLL_QUIET_MS  # a trip in progress is not paused
    e.state = "stand"
    e.quiet = False
    assert e._wake(1.0) != ec.POLL_QUIET_MS


def test_a_hidden_overlay_runs_no_engine_tick_and_asks_for_no_next_one():
    from tests.test_overlay_runner import make
    from tests._wait import wait_for

    r, _fake, clock, *_ = make()
    assert r.start()
    r.show()
    assert wait_for(lambda: r.host.visible)
    r.visible = False  # the runner's own flag for a hidden window (hide, a fullscreen app, a snooze)
    calls: list[float] = []
    real = r.engine.update
    r.engine.update = lambda *a, **k: (calls.append(1), real(*a, **k))[1]
    assert r._system("tick", clock(), (0, 0)) is None
    assert calls == []
    r.stop()
