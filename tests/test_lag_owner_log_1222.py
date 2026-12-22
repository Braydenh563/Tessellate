"""The owner's lag log of 2026-12-22 (Windows desktop app, 2560x1504 at 200 percent): what it named, run in node.

Every clock here is a stub: a timer or a frame runs when the test says so.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import frontend_text
from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _node(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


def _function(file: str, name: str) -> str:
    js = unwrapped(frontend_text(file))
    start = js.index(f"function {name}(")
    return js[start : js.index("\n}", start) + 2]


SECTION = r"""
const timers = [];
globalThis.setTimeout = (fn) => timers.push(fn);
globalThis.clearTimeout = (id) => { if (id) timers[id - 1] = null; };
globalThis.requestAnimationFrame = (fn) => timers.push(fn);
const run = () => { while (timers.some(Boolean)) { const due = timers.splice(0); for (const fn of due) fn?.(); } };
let changed = null;
globalThis.MutationObserver = class { constructor(cb) { changed = cb; } observe() {} disconnect() {} };
const pane = { querySelectorAll: () => [1, 2, 3], classList: { contains: () => false } };
const modal = { closed: false, classList: { contains: () => modal.closed } };
globalThis.document = { getElementById: (id) => (id === "settings-modal" ? modal : null) };
const $ = (id) => (id === "settings-appearance" ? pane : { value: "" });
let settingsIndexWatch = null, helpTopicsLoad = null, helpTopicsFull = false, currentSettingsSection = "appearance";
const lazyScript = () => ({ then: () => {} });
let built = 0;
const settingsIndexBuild = () => { built += 1; };
"""


def test_a_change_to_a_closed_settings_pane_measures_nothing():
    """The zoom key writes the slider, its readout and its field in Settings, Appearance; the section index
    rebuilt itself for that, a style and layout of the window (86 + 42ms over four presses at 4x CPU)."""
    counts = _node(
        SECTION
        + _function("settings-find.js", "settingsIndexWatchSection")
        + """
settingsIndexWatchSection("appearance"); run();
const opened = built;
changed(); run();
const whileOpen = built - opened;
modal.closed = true;
changed(); run();
const whileClosed = built - opened - whileOpen;
modal.closed = false;
settingsIndexWatchSection("appearance"); run();
console.log(JSON.stringify([opened, whileOpen, whileClosed, built - opened - whileOpen - whileClosed]));
"""
    )
    assert counts[0] >= 1 and counts[1] == 1, "an open Settings keeps its index current"
    assert counts[2] == 0, "a closed one is left alone"
    assert counts[3] >= 1, "and the next open builds it again"


HINT = r"""
const log = [];
const jobs = [];
const observeSize = (box, job) => jobs.push([box, job]);
globalThis.getComputedStyle = () => { log.push("read"); return { paddingLeft: "0", paddingRight: "0" }; };
globalThis.document = { createElement: () => ({ getContext: () => ({ measureText: (t) => ({ width: t.length }) }) }) };
const EDITOR_SURFACES = { a: 1, b: 1 };
const EDITOR_MENU_HINT = "Type / for commands";
const mk = (id, clientWidth) => {
  const attrs = { rows: "1", placeholder: "Ask" };
  return { id, dataset: {}, clientWidth, getAttribute: (n) => attrs[n], setAttribute: (n, v) => { log.push("write"); attrs[n] = v; }, attrs };
};
"""


def test_the_slash_hint_reads_in_the_read_phase_and_writes_in_the_write_phase():
    """`observeSize` settles every job's reads before any job's writes; the hint wrote its placeholder while reading."""
    got = _node(
        HINT
        + _function("editor-boot.js", "editorHintPlaceholder")
        + "\neditorHintPlaceholder.text = "
        + _function("editor-boot.js", "editorHintText")
        + """
const wide = mk("a", 400), narrow = mk("b", 10);
for (const box of [wide, narrow]) editorHintPlaceholder(box);
log.length = 0;
const values = jobs.map(([, job]) => job.read([]));
const reads = log.join();
jobs.forEach(([, job], i) => job.write?.(values[i]));
log.length = 0;
jobs.map(([, job]) => job.read([])).forEach((v, i) => jobs[i][1].write?.(v));
console.log(JSON.stringify([reads.includes("write"), wide.attrs.placeholder, narrow.attrs.placeholder, log.includes("write")]));
"""
    )
    assert got[0] is False, "a write in the read phase settles the page again for the next job"
    assert got[1] == "Ask. Type / for commands."
    assert got[2] == "Ask"
    assert got[3] is False, "a box whose words did not change is not written"


@pytest.fixture
def reporter():
    """The real lag-watch.js on `test_lag_attribution_1031`'s stubs, on a clock the test moves."""
    from tests.test_lag_attribution_1031 import _node as run

    def rows(body: str):
        return run('let t = 5_000_000; Date.now = () => t; const late = (at, extra = {}) => ({ duration: 814, startTime: at, scripts: [], renderStart: at + 811, blockingDuration: 0, ...extra });\n' + body)

    return rows


def test_a_frame_the_screen_kept_waiting_is_not_the_pages_lag(reporter):
    """Measured in Chromium with every frame held back 800 ms and the page asleep: `long-animation-frame` 814 ms,
    blocked 0, 811 of it before rendering, no script. The log called it "the browser's own style, layout or
    garbage collection", 600 to 1229 ms on every surface while nobody touched the app."""
    out = reporter(
        r"""
for (let i = 0; i < 40; i++) { t += 1000; run("lagFrame")(late(9000 + i * 1000)); }
const first = run("LAG.queue").map((e) => [e.kind, e.cause]);
t += 11 * 60 * 1000; run("LAG.queue.splice(0)"); run("lagFrame")(late(900000, { duration: 1229, renderStart: 901226 }));
console.log(JSON.stringify([first, run("LAG.queue").map((e) => [e.kind, e.ms, e.times])]));
"""
    )
    assert len(out[0]) == 1, "forty late frames in a row are one line, not forty"
    kind, cause = out[0][0]
    assert kind == "screen" and "the page was free" in cause and "garbage" not in cause
    assert out[1] == [["screen", 1229, 40]], "ten minutes on, one line says how many there were"


def test_a_frame_the_page_was_busy_in_still_says_so(reporter):
    out = reporter(
        r"""
run("lagFrame")(late(9000, { blockingDuration: 700 }));
t += 1000;
run("lagFrame")(late(19000, { scripts: [{ duration: 30, sourceURL: "/js/a.js", sourceFunctionName: "f" }] }));
console.log(JSON.stringify(run("LAG.queue").map((e) => [e.kind, e.cause])));
"""
    )
    assert [kind for kind, _ in out] == ["frame", "frame"]
    assert "the browser's own style, layout or garbage collection" in out[0][1]
    assert out[1][1].startswith("a.js f 30ms")


def test_a_press_that_waited_for_the_screen_says_so(reporter):
    out = reporter(
        r"""
ctx.performance.getEntriesByType = () => [late(9000)];
run("lagInput")({ name: "pointerdown", duration: 832, startTime: 9010, processingStart: 9011, processingEnd: 9013, target: el("BUTTON", "tab-btn-notes") });
console.log(JSON.stringify(run("LAG.queue").map((e) => e.cause)));
"""
    )
    assert out == ["pointerdown on button#tab-btn-notes; the page was free for 811ms of it, waiting for the screen"]
