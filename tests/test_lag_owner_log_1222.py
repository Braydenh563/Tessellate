"""Source text: the functions named by the owner's lag log of 2026-12-22 (Windows desktop app, 2560x1504 at 200 percent) are
cut out of the files and run in node; two tests read a stylesheet or an order of calls, which only a browser could time.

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


def test_the_hint_pass_leaves_the_boxes_it_has_wired_alone():
    """Every surface built asked every box again, and each answer measured its box: 92ms on the first Settings open."""
    asked = _node(
        r"""
const boxes = { a: { id: "a", dataset: {} }, b: { id: "b", dataset: { hintBase: "Ask" } } };
const EDITOR_SURFACES = { a: 1, b: 1, c: 1 };
globalThis.document = { getElementById: (id) => boxes[id] || null };
const asked = [];
const editorHintPlaceholder = (box) => asked.push(box.id);
"""
        + _function("editor-boot.js", "editorHintAllPlaceholders")
        + "\neditorHintAllPlaceholders(); console.log(JSON.stringify(asked));"
    )
    assert asked == ["a"]


def test_no_state_class_on_the_root_restyles_every_element():
    """`html.wb-eyedropping *` made the eyedropper's press restyle 2,374 elements, 160ms at 4x CPU, and its end 149ms."""
    import re

    found = set()
    for sheet in sorted((ROOT / "frontend" / "css").glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)
        found |= set(re.findall(r"(?:html|:root|body)\.([\w-]+)\s+\*(?![\w-])", css))
    assert not found, sorted(found)


def test_the_board_sidebar_opens_without_a_layout_in_the_press():
    """The press on a rail tab forced 145 to 187ms at 4x CPU: `tabIndex` on the focused tab after the panel was shown,
    then the search's focus before the frame."""
    js = unwrapped(frontend_text("whiteboard-library.js"))
    body = js[js.index("function wbOpenSidebar(") :]
    body = body[: body.index("\n}\n")]
    assert body.index("button.tabIndex =") < body.index('panel.classList.remove("hidden")')
    focus = body[body.index("wbLoadLibrary().then(") : body.index('want === "notes"')]
    assert focus.index("afterFrames(") < focus.index(".focus(")


def test_the_companions_look_does_not_hold_the_frame_back():
    """`afterLayout` runs in the frame's own update, before its paint. A look there kept every frame of a Library view
    waiting (1,453ms over eight presses at 6x CPU, in `ResizeObserverCallback`); it runs in a task after the paint, and a
    page written to in between is waited out as before."""
    js = unwrapped(frontend_text("avatars-state.js"))
    start = js.index("  afterClean(fn, tries = 6")
    clean = js[start : js.index("\n  },\n", start) + 4]
    got = _node(
        r"""
let now = 1000;
globalThis.performance = { now: () => now };
globalThis.window = {};
const tasks = [], frames = [], hooks = [];
globalThis.scheduler = { postTask: (fn) => tasks.push(fn) };
const afterFrames = (fn) => frames.push(fn);
const nmb = { pageAt: 0, lastInput: 0, afterLayout: (fn) => hooks.push(fn), """
        + clean
        + r""" };
const frame = () => { frames.splice(0).forEach((f) => f()); now += 5; hooks.splice(0).forEach((f) => f()); };
const paint = () => { now += 5; tasks.splice(0).forEach((f) => f()); };
const ran = [];
nmb.afterClean(() => ran.push("look"), 3, () => ran.push("snap"));
frame();
const held = ran.length;
paint();
const clean = ran.splice(0);
nmb.afterClean(() => ran.push("look"), 3, () => ran.push("snap"));
frame(); nmb.pageAt = now + 1; paint();
const written = ran.slice();
now += 50; frame(); paint();
const next = ran.splice(0);
nmb.afterClean(() => ran.push("look"), 1, () => ran.push("snap"));
frame(); nmb.pageAt = now + 1; paint();
console.log(JSON.stringify([held, clean, written, next, ran]));
"""
    )
    assert got == [0, ["look"], [], ["look"], ["snap"]]


def test_a_closed_log_is_not_drawn():
    """The quarter-second draw outlived the Settings window that asked for it, and laid up to 500 rows out behind it."""
    js = unwrapped(frontend_text("settings-controls-appearance.js"))
    start = js.index("renderActiveLogView.soon = (toBottom) => {")
    soon = js[start : js.index("\n};\n", start) + 4]
    drawn = _node(
        r"""
let logScreenOpen = true, drawn = 0, ids = 0;
const due = new Map();
globalThis.setTimeout = (fn) => { due.set(++ids, fn); return ids; };
globalThis.clearTimeout = (id) => due.delete(id);
const later = () => { const now = [...due.values()]; due.clear(); now.forEach((fn) => fn()); return drawn; };
const scrollLogToBottom = () => {}, stopLogStream = () => {}, setLogLive = () => {};
const $ = () => ({ dataset: { state: "live" } });
const renderActiveLogView = () => { drawn += 1; };
"""
        + soon
        + _function("settings-log.js", "closeLogs")
        + r"""
const out = [];
renderActiveLogView.soon(); out.push(later());
renderActiveLogView.soon(); closeLogs(); out.push(later());
renderActiveLogView.soon(); out.push(later());
console.log(JSON.stringify(out));
"""
    )
    assert drawn == [1, 1, 2]


def test_a_bundled_observer_is_named_by_its_file_and_place():
    """The owner's worst rows (a 498ms `ResizeObserverCallback`) said only "bundle.js", which is every lazy surface."""
    out = _node(
        "const LAG_RAF = { at: () => null }; const lagRafTop = () => ''; const lagApiWho = () => ''; const lagIsExtension = () => false;"
        + _function("lag-watch.js", "lagFile")
        + _function("lag-watch.js", "lagScriptCause")
        + r"""
const script = (sourceURL, over) => ({ sourceURL, duration: 498, invoker: "ResizeObserverCallback", sourceCharPosition: 110885, forcedStyleAndLayoutDuration: 428, ...over });
const at = "http://127.0.0.1:8000/";
console.log(JSON.stringify([
  lagScriptCause([script(at + "bundle.js?f=avatars-acts.js,avatars-state.js&h=1x")]),
  lagScriptCause([script(at + "bundle.js?f=graph.js&h=1x", { sourceFunctionName: "draw" })]),
  lagScriptCause([script(at + "js/prefs.js?v=1")]),
]));
"""
    )
    assert out == [
        "bundle.js[avatars-acts.js] ResizeObserverCallback@110885 498ms (forced layout 428ms)",
        "bundle.js[graph.js] draw 498ms (forced layout 428ms)",
        "prefs.js ResizeObserverCallback@110885 498ms (forced layout 428ms)",
    ]
