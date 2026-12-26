"""Source text: the idle watch is lifted from lag-watch.js and run in node's vm, as no unit test can idle a browser for ten seconds.

The lag reporter names what keeps the page busy at idle (L-ui-modernisation-240).

Atlas's idle main thread sat at about 310 ms a second in some owner runs and at 100 to 150 in others; no quiet run, no
4x throttle with every core busy, reproduced the high mode. So the reporter names it the next time it happens: after
ten seconds with no input and the page shown, an idle callback loop sums the free time the browser offers; ten seconds
over 100 ms busy writes one "idle" row naming the frame loops, the timers and the running animations. The real file
runs in node on stubs, with a fixed clock.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped_copy

ROOT = Path(__file__).resolve().parents[1]
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HARNESS = r"""
const vm = require("vm");
const fs = require("fs");
let clock = 1e6, perf = 0, freeEach = 50;
const notes = [], idle = [];
const ctx = {
  console, Math, Number, Object, Set, Map, WeakMap, JSON, Error, String, Array, URL,
  Date: { now: () => clock }, performance: { now: () => perf },
  LAZY_MODULES: {}, prefs: { get: (k, d) => d, set() {} }, recordBrowserLog() {}, api: () => Promise.resolve(),
  document: { hidden: false, visibilityState: "visible", getElementsByTagName: () => [], addEventListener() {},
    getAnimations: () => [
      { playState: "running", effect: { target: { closest: () => ({ id: "nm-buddy" }) } } },
      { playState: "running", effect: { target: { closest: () => ({ id: "nm-buddy" }) } } },
      { playState: "paused", effect: { target: { closest: () => ({ id: "dash" }) } } },
    ] },
  requestIdleCallback: (fn) => idle.push(fn),
  navigator: { hardwareConcurrency: 4 }, innerWidth: 1440, innerHeight: 900,
};
const queued = [];
const nativeST = (fn, ms) => { queued.push(fn); return 7; };
ctx.window = { devicePixelRatio: 1, setTimeout: nativeST, setInterval: nativeST };
ctx.window.window = ctx.window;
ctx.setTimeout = nativeST;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), ctx);
vm.runInContext("lagNote = (kind, ms, cause) => globalThis.__note(kind, ms, cause)", ctx);
ctx.__note = (kind, ms, cause) => notes.push({ kind, ms: Math.round(ms), cause });
const I = vm.runInContext("LAG_IDLE", ctx);
const bucket = new Map([["atlasTailFrame", { n: 60, ms: 40 }], ["graphTick", { n: 2, ms: 3 }]]);
// One second: the idle loop runs its pending callbacks with `freeEach` ms offered across 20 idle periods.
const second = () => {
  clock += 1000;
  for (let i = 0; i < 20; i += 1) { perf += 50; if (!idle.length) I.arm(); const fn = idle.shift(); if (fn) fn({ timeRemaining: () => freeEach }); }
  I.second(bucket);
};
"""


def _node(body: str):
    run = subprocess.run(["node", "-e", HARNESS + body, str(unwrapped_copy(ROOT / "frontend/js/lag-watch.js"))], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


@needs_node
def test_ten_busy_idle_seconds_write_one_row_naming_loops_timers_and_animations():
    out = _node(
        r"""
I.inputAt = clock;
for (let i = 0; i < 9; i += 1) second();          // under ten quiet seconds: the loop is not running
const before = { on: I.on, pending: idle.length };
second();                                          // ten quiet seconds: the loop starts
freeEach = 35;                                     // 20 x 35 = 700 free, so 300 ms busy a second
second();
const wrapped = ctx.window.setTimeout !== nativeST;
// A timer set while the spell lasts is counted under its owner when it runs.
ctx.window.setTimeout(function pollWire() { perf += 12; }, 50);
queued.pop()();
for (let i = 0; i < 9; i += 1) second();
process.stdout.write(JSON.stringify({ before, wrapped, notes, restored: ctx.window.setTimeout === nativeST, on: I.on }));
"""
    )
    assert out["before"] == {"on": False, "pending": 0}
    assert out["wrapped"] is True, "timers are wrapped once a busy idle second is seen"
    assert len(out["notes"]) == 1
    note = out["notes"][0]
    assert note["kind"] == "idle" and abs(note["ms"] - 300) <= 15  # 100 ms windows: the last one of a run is cut
    assert f"{note['ms']} ms/s for 10 s with no input" in note["cause"]
    assert "frame loops: atlasTailFrame 400ms" in note["cause"] and "graphTick 30ms" in note["cause"]
    # The owner is the setter's file from its stack (`lagRafOwner`, as for frame loops); on stubs there is none.
    assert "timers: unknown 12ms x1" in note["cause"], note["cause"]
    assert "animations: #nm-buddy 2" in note["cause"] and "#dash" not in note["cause"]
    assert out["restored"] is True, "the timers are handed back after the row"
    assert out["on"] is True


@needs_node
def test_input_or_a_hidden_page_ends_the_spell_and_a_calm_second_resets_it():
    out = _node(
        r"""
I.inputAt = clock - 20000;
second(); freeEach = 35;
for (let i = 0; i < 5; i += 1) second();
const mid = I.busy.length;
freeEach = 50; second();                           // a calm second: the count starts again
const calm = { busy: I.busy.length, wrapped: !!I.timers, on: I.on };
freeEach = 35; second(); second();
I.inputAt = clock; second();                       // input: the loop stops
const input = { on: I.on, busy: I.busy.length, wrapped: !!I.timers };
I.inputAt = clock - 20000; second(); second();
ctx.document.hidden = true; second();
process.stdout.write(JSON.stringify({ mid, calm, input, hidden: { on: I.on, busy: I.busy.length }, notes: notes.length }));
"""
    )
    assert out["mid"] == 5
    assert out["calm"] == {"busy": 0, "wrapped": False, "on": True}
    assert out["input"] == {"on": False, "busy": 0, "wrapped": False}
    assert out["hidden"] == {"on": False, "busy": 0}
    assert out["notes"] == 0


@needs_node
def test_withheld_idle_callbacks_with_on_time_timers_are_not_a_busy_thread_but_late_timers_are():
    # L463 report: 986 to 1000 ms a second in every row while the real task time was 4 to 30 ms.
    out = _node(
        r"""
I.inputAt = clock - 20000;
second();                                          // the loop starts, with its 50 ms timer chain
freeEach = 0;                                      // the browser offers no idle time at all
const run = (lateMs) => {
  for (let i = 0; i < 10; i += 1) {
    I.late = lateMs;                               // what the timer chain summed this second
    second();
  }
};
run(5);                                            // timers on time: callbacks withheld, an artifact
const artifact = notes.length;
run(600);                                          // timers 600 ms late: the thread really was busy
process.stdout.write(JSON.stringify({ artifact, real: notes.map((n) => n.ms) }));
"""
    )
    assert out["artifact"] == 0
    assert out["real"] == [1000]


def test_the_sampler_tick_feeds_the_idle_watch_and_every_input_resets_it():
    src = (ROOT / "frontend" / "js" / "lag-watch.js").read_text(encoding="utf-8")
    tick = src[src.index("const tick = () => {") : src.index("};", src.index("const tick = () => {"))]
    assert "LAG_IDLE.second(LAG_RAF.bucket)" in tick
    assert tick.index("LAG_IDLE.second") < tick.index("lagRafClose()"), "read the bucket before the sampler clears it"
    resets = src[src.index("Any input ends an idle spell") :][:400]
    for t in ('"pointermove"', '"wheel"', '"keydown"', '"pointerdown"', '"touchstart"'):
        assert t in resets


@needs_node
def test_the_idle_loop_asks_for_one_callback_per_beat_not_one_per_idle_period():
    # audit 2026-12-06 perf #15: 76 idle callbacks a second kept the page awake (L-general-166).
    out = _node(
        r"""
I.inputAt = clock - 20000;
second();
let asked = 0;
const count = ctx.requestIdleCallback;
ctx.requestIdleCallback = (fn) => { asked += 1; return count(fn); };
for (let i = 0; i < 10; i += 1) { perf += 100; const f = idle.shift(); if (f) f({ timeRemaining: () => 50 }); I.beat(perf); const t = queued.shift(); }
process.stdout.write(JSON.stringify({ asked }));
"""
    )
    assert out["asked"] <= 10


@needs_node
def test_an_idle_period_cut_by_a_frame_is_not_busy_time():
    # Owner, 2026-12-23: "400 ms of every second on every page"; a light 60-frame loop leaves 15 of every 16.7 ms, the page's
    # own estimate read that as 720 ms a second busy (90 of real task time), and a page at rest as 144 (9).
    out = _node(
        r"""
I.inputAt = clock - 20000;
second();
const run = (left, period) => {                    // one second of idle periods, each `left` ms of `period`
  I.last = perf; I.seen = null; I.free = 0;
  for (let end = perf + 1100, beat = perf; perf < end; perf += period) {
    if (perf >= beat) { I.arm(); beat += I.beatMs; }
    const fn = idle.shift(); if (fn) fn({ timeRemaining: () => left });
  }
  return Math.round(1000 - I.free);
};
process.stdout.write(JSON.stringify({ frames: run(15, 16.7), rest: run(50, 50), busy: run(10, 16.7) }));
"""
    )
    assert out["rest"] <= 60
    assert out["frames"] <= 320 and out["busy"] >= 400
    assert out["frames"] < out["busy"]
