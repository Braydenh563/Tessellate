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

from pathlib import Path

from tests._app_js import app_js_text, frontend_text

ROOT = Path(__file__).resolve().parents[1]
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
calls.length = 0;
onViewportResize(job(7))();
listeners[0][1]();
flush();
out.afterStop = calls.splice(0);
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
    # A job a popup started ends with the popup: `onViewportResize` returns the call that stops it (L-ui-modernisation-401).
    assert got["afterStop"] == ["r1", "r2", "w1", "w2"]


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


DOCK_HARNESS = r"""
const calls = [];
let tight = [];
const dockTight = () => { const t = tight.length ? tight.shift() : false; calls.push("tight:" + t); return t; };
const foldDockArrange = (d, f) => calls.push("arrange:" + f);
const foldDockActions = (d, f) => calls.push("actions:" + f);
const fits = new Function("dockTight", "foldDockArrange", "foldDockActions", SRC + "; return { fitDock, dockFits };")(dockTight, foldDockArrange, foldDockActions);
const makeDock = () => ({ offsetParent: {}, clientWidth: 500, querySelector() { return fits.dockFits.records.get(this)?.level ? {} : null; } });
const at = (dock, width, tights, fn) => { calls.length = 0; tight = tights; dock.clientWidth = width; fn(dock, width); return calls.slice(); };
const full = (d) => fits.fitDock(d);
const known = (d, w) => fits.dockFits.apply(d, fits.dockFits.plan(d, w));
const out = {};

// Tight at 500 with the arrange zone folded as well: the full fit of a dock with nothing folded asks first.
const a = makeDock();
out.full = at(a, 500, [true, true, true], full);
out.narrower = at(a, 450, [], known);
out.sameAgain = at(a, 500, [], known);
// Wider than the widest tight width: the record cannot say, so the full fit unfolds and measures.
out.wider = at(a, 520, [false], known);
// It fitted at 520, so anything wider fits too, and it is unfolded: nothing to write.
out.widerStill = at(a, 600, [], known);
// Between the widest tight (500) and the narrowest fit (520): unknown again, nothing folded, so the cheap fit.
out.between = at(a, 510, [false], known);
// Open again and narrower than both known tight widths: both folds are written, with nothing measured.
out.deepFromOpen = at(a, 490, [], known);

// Arrange zone folded and the row then fits: a narrower width is asked as it stands, never unfolded.
const b = makeDock();
out.level1 = at(b, 500, [true, true, false], full);
out.level1Tight = at(b, 480, [true], known);
out.level1Deeper = at(b, 470, [], known);
const c = makeDock();
at(c, 500, [true, true, false], full);
out.level1Fits = at(c, 495, [false], known);
// Wider than the widest tight, with level 1 recorded: level 1 may not be needed, so the full fit.
out.level1Wider = at(c, 520, [false], known);

// No record at all (a dock only just seen): the full fit.
out.unrecorded = at(makeDock(), 400, [false], known);
console.log(JSON.stringify(out));
"""


def _dock_source() -> str:
    text = frontend_text("phone-dock-folding.js")
    return text[text.index("const dockFits") : text.index("function initDockFolding(")]


@needs_node
def test_a_folded_dock_is_not_unfolded_to_be_measured_when_its_fits_say_what_it_needs() -> None:
    """L-ui-modernisation-400: unfold, measure, fold of a folded dock was `dockShown` 33ms and `fitDock` 22ms
    per eight resizes on Notes at 4x. A dock keeps the widths it was seen tight and fitting at, per fold level."""
    script = "const SRC = " + json.dumps(_dock_source()) + ";\n" + DOCK_HARNESS
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert run.returncode == 0, run.stderr
    got = json.loads(run.stdout)
    unfold = ["arrange:false", "actions:false"]
    # The full fit asks first (INBOX 1534), unfolds, folds the arrange zone, then the actions if still tight.
    assert got["full"] == ["tight:true", *unfold, "tight:true", "arrange:true", "tight:true", "actions:true"]
    # Folded and no wider than it was seen tight: nothing to measure, nothing written.
    assert got["narrower"] == [] and got["sameAgain"] == []
    # Wider than any tight width: the full fit, which unfolds (the dock is folded).
    assert got["wider"] == [*unfold, "tight:false"]
    # Unfolded and wider than a width it fitted at: nothing to do.
    assert got["widerStill"] == []
    # Between tight and fitting: unknown, so the fit again; nothing is folded, so it only asks.
    assert got["between"] == ["tight:false"]
    assert got["deepFromOpen"] == ["arrange:true", "actions:true"]
    # Arrange folded only: narrower and tight as it stands, the actions fold with no unfold; narrower again, nothing.
    assert got["level1"] == ["tight:true", *unfold, "tight:true", "arrange:true", "tight:false"]
    assert got["level1Tight"] == ["tight:true", "actions:true"]
    assert got["level1Deeper"] == []
    assert got["level1Fits"] == ["tight:false"]
    assert got["level1Wider"][:2] == unfold
    assert got["unrecorded"] == ["tight:false"]


SWAP_HARNESS = r"""
const calls = [];
let tight = [];
const dockTight = () => { const t = tight.length ? tight.shift() : false; calls.push("tight:" + t); return t; };
const foldDockArrange = (d, f) => calls.push("arrange:" + f);
const foldDockActions = (d, f) => calls.push("actions:" + f);
const fits = new Function("dockTight", "foldDockArrange", "foldDockActions", SRC + "; return { fitDock, dockFits };")(dockTight, foldDockArrange, foldDockActions);
const d = { offsetParent: {}, clientWidth: 500, querySelector() { return fits.dockFits.records.get(this)?.level ? {} : null; } };
const step = (tights, fn) => { calls.length = 0; tight = tights; fn(); return calls.slice(); };
const known = () => fits.dockFits.apply(d, fits.dockFits.plan(d, 500));
const out = {};
// "All notes": tight unfolded, fits with the arrange zone folded.
out.first = step([true, true, false], () => fits.fitDock(d));
// The title takes a search count: content never seen, so the full fit learns it.
out.toCount = step([], () => fits.dockFits.swap(d, "all", "count"));
out.countFit = step([true, true, false], known);
// The search cleared: "All notes" is back, it fits as it stands, and its record says level 1: nothing to do.
out.back = step([false], () => fits.dockFits.swap(d, "count", "all"));
out.backPlan = step([], known);
// Taken back while nothing is folded (Notes filled again by a space switch): "settled at 500" was with the fold on.
fits.dockFits.records.get(d).level = 0;
fits.dockFits.records.get(d).at = 500;
fits.dockFits.swap(d, "all", "empty"); tight = [false]; fits.fitDock(d);
out.refolds = step([false], () => { fits.dockFits.swap(d, "empty", "all"); known(); });
fits.fitDock(d);
// Back to a count whose record is kept, but the row is tight as it stands: dropped, the full fit.
out.tightBack = step([true], () => fits.dockFits.swap(d, "all", "count"));
out.tightPlan = step([true, true, false], known);
// A zone moved that the key does not see (the same key): dropped, with nothing read.
out.same = step([], () => fits.dockFits.swap(d, "count", "count"));
out.samePlan = fits.dockFits.records.has(d);
// At most eight contents are kept per dock.
for (let i = 0; i < 20; i++) { tight = [false]; fits.fitDock(d); fits.dockFits.swap(d, "k" + i, "k" + (i + 1)); }
out.kept = fits.dockFits.kept.get(d).size;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_dock_takes_back_what_it_learnt_for_content_it_shows_again() -> None:
    """L-general-509: Notes' title zone carries the search count ("All notes" to "All notes: 160 of 205"), and
    a zone moving with the dock's width the same dropped the record, so each type and each clear was a full fit
    (67 ms over 3 calls at 4x). The record is kept per content, keyed by the widths of the zones that do not flex."""
    script = "const SRC = " + json.dumps(_dock_source()) + ";\n" + SWAP_HARNESS
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert run.returncode == 0, run.stderr
    got = json.loads(run.stdout)
    unfold = ["arrange:false", "actions:false"]
    assert got["first"] == ["tight:true", *unfold, "tight:true", "arrange:true", "tight:false"]
    assert got["toCount"] == []
    assert got["countFit"] == ["tight:true", *unfold, "tight:true", "arrange:true", "tight:false"]
    assert got["back"] == ["tight:false"] and got["backPlan"] == []
    assert got["tightBack"] == ["tight:true"] and got["tightPlan"][:3] == ["tight:true", *unfold]
    assert got["refolds"] == ["tight:false", "arrange:true"]
    assert got["same"] == [] and got["samePlan"] is False
    assert got["kept"] == 8
    fold = frontend_text("phone-dock-folding.js")
    read = fold[fold.index("read: (entries) => {") : fold.index("write: (plan) => {")]
    assert "dockFits.swap(owner, from, contentKey(owner));" in read
    assert "dockFits.records.delete(owner)" not in read


def test_the_listeners_moved_in_399_are_jobs_in_the_phase() -> None:
    sidebar = frontend_text("sidebar-resize.js")
    # The 120ms timer is gone: the refit is a write in the frame after the resize, with no layout read of its own.
    assert "sidebarRefitTimer" not in sidebar and "onViewportResize({" in sidebar
    for name, job in (
        ("editor-selection-bar.js", "onViewportResize({ write: () => selectionBarState.textarea && selectionBarSync() });"),
        ("editor-inline-ai.js", "onViewportResize({ write: () => inlineAiState.textarea && inlineAiPosition() });"),
        ("selection.js", "onViewportResize({ write: hideSelectionPopup });"),
        ("sheets-selects.js", "onViewportResize({ write: replaceOpenToolbarMenus });"),
        ("ai-tools.js", "onViewportResize({ write: placeChatModelPanel });"),
        ("activity-drag.js", "onViewportResize({ write: () => place(saved()) });"),
        ("documents-suggest-panel.js", "onViewportResize({ write: docSuggestFollowAnchor });"),
        ("navigation-scroll.js", "onViewportResize({ write: scheduleUpdate });"),
        ("menus-help.js", "onViewportResize({"),
        ("avatars-sync.js", "onViewportResize({"),
        ("avatars-shape.js", "onViewportResize({ write: nameMarkBuddyIndexReset });"),
        ("shell-reminders.js", "onViewportResize({ write: () => {"),
    ):
        text = frontend_text(name)
        assert job in text, name
        assert 'window.addEventListener("resize"' not in text, name


def test_the_listeners_moved_in_401_are_jobs_in_the_phase() -> None:
    # Per-popup jobs keep the stop call and end it where the popup's other listeners end.
    for name, start, stop in (
        ("math-field.js", "stopResize = onViewportResize({ write: place })", "stopResize();"),
        ("whiteboard-map.js", "stopResize = onViewportResize({ write: away })", "stopResize();"),
        ("whiteboard-commands.js", "chip.stopResize = onViewportResize({ write: chip.onResize })", "chip.stopResize();"),
        ("documents-prose.js", "chip.stopResize = onViewportResize({ write: chip.onScroll })", "chip.stopResize();"),
        ("search-suggest.js", "const stopResize = onViewportResize({ write: onWindow })", "stopResize();"),
        ("tag-suggest.js", "const stopResize = onViewportResize({ write: onWindow })", "stopResize();"),
        ("navigation.js", "const stopResize = onViewportResize({ write: () => menu.open && placeDockMenuInWindow(menu, list) })", "stopResize();"),
        ("diagram-split.js", "const stop = onViewportResize({", "stop()"),
        ("timeline-calendar.js", "const stop = onViewportResize({ read: () => (pane.isConnected ? more() : stop())", "stop()"),
    ):
        text = frontend_text(name)
        assert start in text and stop in text, name
    # A handler that read the layout and then wrote it has the two halves as the job's read and write.
    for name, job in (
        ("composer-lint.js", "onViewportResize({ read: () => state.findings.length && placeRead(), write: (at) => at && placeWrite(at) });"),
        ("tour.js", "onViewportResize({ read: tourReflowRead, write: tourReflowWrite });"),
        ("whiteboard-menus.js", "onViewportResize({ read: liftRead, write: liftWrite });"),
        ("graph-minimap.js", "onViewportResize({ read, write: apply });"),
        ("avatars-mind.js", "read: () => window.innerWidth * window.innerHeight,"),
    ):
        assert job in frontend_text(name), name
    for name, job in (
        ("bg-art.js", "onViewportResize({"),
        ("library-ocr-wire.js", "onViewportResize({ write: () =>"),
        ("panel-movable.js", "onViewportResize({ write: panelWindowResized });"),
        # The pad also runs with none of the app's scripts (tools/sketch-standalone/), so its host hands the phase over.
        ("sketch-host.js", "onResize: (job) => onViewportResize(job),"),
        ("sketch-pad.js", "S.host.onResize?.({"),
        ("whiteboard.js", "onViewportResize({ write: wbScheduleCull });"),  # the board's files, joined
        ("whiteboard.js", "onViewportResize({ write: wbClearCanvasRectCache });"),
        ("menus.js", "onViewportResize({ // the one resize phase (prefs.js)"),
        ("wiring.js", "onViewportResize({ write: () => lazyModuleLoads.has(\"graph\") && placeGraphPopup() });"),
    ):
        assert job in frontend_text(name), name
    # Only the desk companion's own page (no prefs.js there) keeps a listener of its own.
    left = [p.name for p in sorted((ROOT / "frontend" / "js").glob("*.js")) if 'window.addEventListener("resize"' in p.read_text(encoding="utf-8")]
    assert left == ["desk-companion.js", "prefs.js"], left


ECHO_HARNESS = r"""
const calls = [];
const dockTight = () => { calls.push("tight"); return true; };
const foldDockArrange = (d, f) => calls.push("arrange:" + f);
const foldDockActions = (d, f) => calls.push("actions:" + f);
const fits = new Function("dockTight", "foldDockArrange", "foldDockActions", SRC + "; return { fitDock, dockFits };")(dockTight, foldDockArrange, foldDockActions);
const d = { offsetParent: {}, clientWidth: 684, querySelector() { return null; } };
fits.fitDock(d);
const out = { same: fits.dockFits.plan(d, 684), other: fits.dockFits.plan(d, 690) };
fits.dockFits.apply(d, 2);
out.at = fits.dockFits.records.get(d).at;
console.log(JSON.stringify(out));
"""


RESEEN = r"""
const calls = [];
const frames = [];
globalThis.requestAnimationFrame = (fn) => frames.push(fn);
globalThis.window = { addEventListener: () => {} };
let report = null;
globalThis.ResizeObserver = class {
  constructor(cb) { report = cb; }
  observe() {}
  unobserve() {}
};
const { observeSize } = new Function(SRC + "; return { observeSize };")();
const job = (n) => ({ read: () => { calls.push("r" + n); return n; }, write: (v) => calls.push("w" + v) });
const flush = () => { while (frames.length) frames.shift()(); };
const box = (w, h) => ({ width: w, height: h });
const out = {};
const bar = { id: "bar" };
observeSize(bar, job(1), true);
observeSize(bar, job(2));
report([{ target: bar, contentRect: box(800, 40) }]);
flush();
out.first = calls.splice(0);
observeSize(bar, job(3));
report([{ target: bar, contentRect: box(800, 40) }]);
flush();
out.again = calls.splice(0);
report([{ target: bar, contentRect: box(900, 40) }]);
flush();
out.resized = calls.splice(0);
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_width_a_full_fit_just_settled_is_not_fitted_again() -> None:
    """L-general-535: the fit depends on the width alone, and the Graph dock was fitted twice at 684px (67 and
    71ms at 4x), the second an echo of its own fold. A deeper fold by `apply` forgets the width."""
    script = "const SRC = " + json.dumps(_dock_source()) + ";\n" + ECHO_HARNESS
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert run.returncode == 0, run.stderr
    got = json.loads(run.stdout)
    assert got["same"] == "none" and got["other"] != "none"
    assert got["at"] is None


@needs_node
def test_observing_again_reports_to_the_job_that_asked_not_its_neighbours() -> None:
    """A tab press re-observed `#tab-bar` for the glide, and the report ran every job on the
    bar, `tabBarJob`'s next-frame read among them: a forced style and layout of the arriving
    page each press (25 to 76ms at 4x, the owner's `prefs.js afterFrames 54ms`), the bar's size
    unchanged. An unchanged box reports only to the jobs that observed it since its last report.
    """
    script = "const SRC = " + json.dumps(_phase_source()) + ";\n" + RESEEN
    run = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, timeout=30, check=False
    )
    assert run.returncode == 0, run.stderr
    got = json.loads(run.stdout)
    assert got["first"] == ["r2", "w2", "r1", "w1"]
    assert got["again"] == ["r3", "w3"]
    assert sorted(got["resized"]) == ["r1", "r2", "r3", "w1", "w2", "w3"]
