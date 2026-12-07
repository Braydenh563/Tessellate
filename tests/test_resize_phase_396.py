"""Source text: the scheduler is run in node, but which listeners moved onto it is wiring a test can only read.

One resize phase: every job's reads, then every job's writes (L-ui-modernisation-396).

A window resize reached dozens of listeners and observers, each reading the layout another had
just written: per eight resizes on Notes at 4x CPU, 305 to 350ms of forced layout and 305 to
347ms of ResizeObserver callbacks before; 178 to 188 and 125 to 146 after (`m.js`, the row's
measure). These pin the scheduler's order in node and the wiring of the jobs moved onto it.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text, frontend_text

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _phase_source() -> str:
    prefs = frontend_text("prefs.js")
    start = prefs.index("function afterFrames(")
    end = prefs.index("\n})();\n", prefs.index("function observeSize(")) + 6
    return prefs[start:end]


HARNESS = r"""
const calls = [];
const errors = [];
process.on("uncaughtException", (e) => errors.push(e.message));
const frames = [];
globalThis.requestAnimationFrame = (fn) => frames.push(fn);
const listeners = [];
globalThis.window = { addEventListener: (type, fn) => listeners.push([type, fn]) };
let report = null;
const seen = [];
globalThis.ResizeObserver = class {
  constructor(cb) { report = cb; }
  observe(el) { seen.push("o" + el.id); }
  unobserve(el) { seen.push("u" + el.id); }
};
const { onViewportResize, observeSize } = new Function(SRC + "; return { onViewportResize, observeSize };")();
const job = (n) => ({ read: () => { calls.push("r" + n); return n; }, write: (v) => calls.push("w" + v) });
const flush = () => { while (frames.length) frames.shift()(); };
const out = {};

onViewportResize(job(1));
onViewportResize(job(2));
out.listeners = listeners.filter(([t]) => t === "resize").length;
listeners[0][1]();
listeners[0][1]();
out.framesAsked = frames.length;
flush();
out.viewport = calls.splice(0);

const a = { id: "a" };
const b = { id: "b" };
observeSize(a, job(3));
observeSize(b, job(4));
observeSize(a, job(5), true);
report([{ target: a }, { target: b }]);
out.report = calls.splice(0);
flush();
out.nextFrame = calls.splice(0);

const both = { read: (entries) => calls.push("n" + entries.length) };
observeSize(a, both);
observeSize(b, both);
seen.length = 0;
observeSize(a, both);
out.reobserve = seen.splice(0);
report([{ target: a }, { target: b }]);
out.joined = calls.filter((c) => c[0] === "n");
flush();
calls.length = 0;

const c = { id: "c" };
observeSize(c, { read: () => { throw new Error("bad read"); }, write: () => calls.push("wbad") });
observeSize(c, job(6));
report([{ target: c }]);
out.afterThrow = calls.splice(0);
setTimeout(() => { out.errors = errors; console.log(JSON.stringify(out)); }, 0);
"""


@needs_node
def test_every_read_runs_before_any_write_in_one_frame() -> None:
    script = "const SRC = " + json.dumps(_phase_source()) + ";\n" + HARNESS
    run = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, timeout=30, check=False
    )
    assert run.returncode == 0, run.stderr
    got = json.loads(run.stdout)
    # One window listener for every job; two resizes before a frame ask for one frame.
    assert got["listeners"] == 1
    assert got["framesAsked"] == 1
    assert got["viewport"] == ["r1", "r2", "w1", "w2"]
    # In the observer's report (the layout is clean there) reads first, then writes; a job
    # asked for the next frame waits for it, out of the report.
    assert got["report"] == ["r3", "r4", "w3", "w4"]
    assert got["nextFrame"] == ["r5", "w5"]
    # Observing again reports again (Blink ignores a second observe of the same box).
    assert got["reobserve"] == ["ua", "oa"]
    # A job watching two boxes reads once, with both entries.
    assert got["joined"] == ["n2"]
    # A read that throws is reported and its write skipped; its neighbours still run.
    assert got["afterThrow"] == ["r6", "w6"]
    assert got["errors"] == ["bad read"]


def test_the_measured_listeners_are_jobs_in_the_phase() -> None:
    js = app_js_text()

    def body(name: str) -> str:
        start = js.index(f"function {name}(")
        return js[start : js.index("\n}\n", start)]

    for name in (
        "initHeaderHeightToken",
        "initNotesSubtabHeightToken",
        "initDockFolding",
        "glideStrip",
        "edgeFadeWire",
    ):
        assert "new ResizeObserver" not in body(name), name
        assert "observeSize(" in body(name), name
    shell = frontend_text("shell-reminders.js")
    assert "onViewportResize(tabBarJob);" in shell
    assert 'window.addEventListener("resize", syncTabOverflowFade' not in shell
    # A changed tab-bar mode moved the strip: its fade is read in the next frame, not after its own write.
    assert "if (header.className !== was) return resizeNextFrame(tabBarJob);" in body(
        "syncTabOverflowFade"
    )
