"""Source text: the pieces live inside page closures no test can import, so each is cut out of its file and run in node.

The owner's reports of 2026-12-23.

Logs drew behind every other page; the Dashboard showed nothing between its outline and its widgets; a list's placeholders
were the other view's; the graph zoomed out and back on every refit; the drag grip stood over the gap beside a ticked card;
the Files side pane stood bare until its code was in.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node runs the app's own functions")


def _cut(name: str, start: str, end: str) -> str:
    """The stretch of a script from `start` through the first `end` after it."""
    text = (JS_DIR / name).read_text(encoding="utf-8")
    at = text.index(start)
    return text[at : text.index(end, at) + len(end)]


def _run(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_logs_draw_nothing_unseen_catch_up_once_and_pace_by_the_last_draw():
    block = _cut("settings-controls-appearance.js", "const logShows = ()", 'window.addEventListener("panel-restored", logCatchUp);')
    out = _run(
        """
let shown = true, clock = 0, cost = 0, draws = 0, logScreenOpen = true;
const timers = [], heard = {};
const document = { hidden: false, addEventListener: (t, f) => (heard[t] = f) };
const window = { addEventListener: (t, f) => (heard[t] = f) };
const performance = { now: () => clock };
const setTimeout = (f, ms) => timers.push({ f, ms });
const tick = () => { const t = timers.shift(); t.f(); return t.ms; };
const $ = (id) => (id === "settings-logs" ? { checkVisibility: () => shown } : { dataset: { state: "live" } });
function renderActiveLogView() { draws++; clock += cost; }
function scrollLogToBottom() {}
"""
        + block
        + """
const out = {};
shown = false;
for (let i = 0; i < 5; i++) renderActiveLogView.soon();
out.minimised = [timers.length, draws];
shown = true; document.hidden = true; renderActiveLogView.soon();
out.windowHidden = [timers.length, draws];
document.hidden = false;
heard["panel-restored"](); heard["visibilitychange"]();
out.queued = timers.length;
cost = 120; out.firstWait = tick(); out.afterReturn = draws;
heard["panel-restored"]();
out.nothingOwed = timers.length;
renderActiveLogView.soon(); out.afterSlow = tick();
cost = 9000; renderActiveLogView.soon(); tick(); renderActiveLogView.soon(); out.most = tick();
renderActiveLogView.soon(); shown = false; const before = draws; tick(); out.hidBeforeTimer = [draws - before, renderActiveLogView.owed];
console.log(JSON.stringify(out));
"""
    )
    assert out["minimised"] == [0, 0] and out["windowHidden"] == [0, 0]
    assert out["queued"] == 1 and out["afterReturn"] == 1 and out["nothingOwed"] == 0
    assert out["firstWait"] == 250 and out["afterSlow"] == 1200 and out["most"] == 5000
    assert out["hidBeforeTimer"] == [0, True]


def test_the_dashboards_outline_takes_over_from_the_pages_and_a_superseded_draw_uncovers_nothing():
    block = _cut("dashboard-widgets.js", "const mine = () =>", "dashFillingSkeletonDone(outline);\n  }));")
    out = _run(
        """
async function run(superseded) {
  const log = [], frames = [];
  let pageOutline = [], gen = 1, filling = true, done;
  const window = {}, renderDashboard = { gen: 1 }, drawing = [1, 2];
  const settled = (window.dashSettled = new Promise((r) => (done = r)));
  const grid = { classList: { contains: () => filling, remove: () => { filling = false; log.push("uncovered"); } } };
  const afterFrames = (f) => frames.push(f);
  const flush = () => { while (frames.length) frames.shift()(); };
  const pageArrives = { with: (el, f) => pageOutline.push(f) };
  const dashFillingSkeleton = () => (log.push("outline"), "o");
  const dashFillingSkeletonDone = (o) => log.push(o ? "outline gone" : "no outline");
  const sizeDashWidgets = () => log.push("sized");
  let outline = null;
  """
        + block
        + """
  flush();
  const whilePageOutline = [...log];
  pageOutline.shift()();
  if (superseded) renderDashboard.gen = 2;
  done(); await settled; await null; flush();
  return { whilePageOutline, log, filling };
}
(async () => console.log(JSON.stringify([await run(false), await run(true)])))();
"""
    )
    whole, stale = out
    assert whole["whilePageOutline"] == [], "the grid's outline must not stand under the page's"
    assert whole["log"] == ["outline", "sized", "uncovered", "outline gone"] and not whole["filling"]
    assert stale["log"] == ["outline", "outline gone"] and stale["filling"], "an older draw must not show an empty grid"


def test_waiting_for_the_dashboard_to_fill_ends_when_the_person_leaves():
    block = _cut("dashboard-activity.js", "renderDashboard.filled = async () => {", "\n};")
    out = _run(
        """
let left = false, frames = 0;
const renderDashboard = { drawn: 1, away: () => left };
const grid = { classList: { contains: () => true } };
const $ = () => grid;
const afterFrames = (f) => { if (++frames === 3) left = true; if (frames > 50) throw new Error("waits for ever"); Promise.resolve().then(f); };
"""
        + block
        + """
renderDashboard.filled().then((g) => console.log(JSON.stringify([g, renderDashboard.drawn, frames])));
"""
    )
    assert out == [None, None, 3]


def test_list_placeholders_are_remembered_for_each_view_and_density():
    memory = _cut("notes-list-load.js", "function skeletonRemember(container) {", '.filter(Boolean).join(" ");')
    show = _cut("notes-list-view.js", "showSkeletons.most = ", "\n}\n")
    out = _run(
        """
let store = {}, density = "";
const prefs = { json: (k, d) => store[k] || d, setJSON: (k, v) => (store[k] = v), get: () => density };
const innerHeight = 800, activeSpaceId = () => 1, pageArrives = { over: () => null };
const setTimeout = () => 0, resizeNextFrame = () => {};
const document = { createElement: () => ({ style: {}, setAttribute() {}, matches: () => true }) };
const list = (looks, rows) => ({
  id: "library-docs", children: rows, parentElement: null, ariaBusy: null,
  classList: { contains: (c) => looks.includes(c) }, setAttribute() {}, appendChild(el) { this.children.push(el); }, querySelectorAll: () => [],
});
const row = (h, i) => ({ offsetHeight: h, matches: () => false, getBoundingClientRect: () => ({ top: i * h, bottom: (i + 1) * h }) });
"""
        + memory
        + "\n"
        + show
        + """
const drawn = (looks) => { const el = list(looks, []); showSkeletons(el, 3); return [el.children.length, el.children[0].style.height || null]; };
skeletonRemember(list(["library-docs-cards"], [0, 1, 2, 3, 4].map((i) => row(150, i))));
skeletonRemember(list([], [0, 1].map((i) => row(40, i))));
const out = { cards: drawn(["library-docs-cards"]), rows: drawn([]) };
density = "compact";
out.otherDensity = drawn([]);
console.log(JSON.stringify(out));
"""
    )
    assert out == {"cards": [5, "150px"], "rows": [2, "40px"], "otherDensity": [3, None]}


def test_a_refit_goes_straight_to_the_frame_the_last_balance_left():
    balance = _cut("graph-canvas-motion.js", "function gcBalanceFit(s, placed, passes = 0) {", "\n  }\n")
    balance = "".join(_cut("graph-canvas-motion.js", f"function {name}(", "\n  }\n") for name in ("gcDotsBox", "gcOverhang", "gcStands")) + balance
    margins = _cut("graph-render.js", "function fitOverhang(whole, instant) {", "\n  }\n")
    out = _run(
        """
const moves = [];
const GC = { gcVisibleAtTime: () => true };
const gcFitInsets = () => null, gcFitFloor = () => 0.1, gcStill = () => true, gcTickSnaps = () => true, gcRequestDraw = () => {};
const graphFitFrame = (box, W, H, insets, over) => ({ k: (W - over.left - over.right) / (box.maxX - box.minX), x: over.left, y: 0 });
const graphFitClear = (fit) => fit;
const graphMinimapFinite = () => true;
const d3 = { zoomIdentity: { translate: () => ({ scale: (k) => k }) } };
const s = { size: "full", nodes: [{ x: 0, y: 0, r: 5 }, { x: 990, y: 0, r: 5 }], dims: { w: 1000, h: 600 }, layoutKind: "force",
  transform: { k: 1, x: 0, y: 0 }, canvas: null, zoom: { transform: null },
  svg: { interrupt: () => ({ call: (_, k) => { moves.push(k); s.transform = { k, x: s.transform.x, y: 0 }; } }) } };
"""
        + balance
        + """
//: Names keep their size under a zoom: the same screen pixels past the dots at any scale.
const names = () => [{ left: -5 - 91.2 / s.transform.k, right: 995 + 100.8 / s.transform.k, top: -5, bottom: 5 }];
const gcTab = s;
"""
        + margins
        + """
const marginsOf = (instant) => fitOverhang(true, instant);
const out = { guess: marginsOf(false) };
s.transform = { k: 0.96, x: 0, y: 0 };
gcBalanceFit(s, names());
out.next = marginsOf(false);
const balanced = moves.length;
const frame = graphFitFrame({ minX: -5, maxX: 995 }, 1000, 600, null, out.next);
s.transform = { k: frame.k * 0.98, x: 0, y: 0 };
gcBalanceFit(s, names());
out.second = moves.length - balanced;
s.layoutKind = "radial";
out.otherLayout = marginsOf(false);
console.log(JSON.stringify(out));
"""
    )
    guess = {"left": 18, "right": 18, "top": 18, "bottom": 18}
    assert out["guess"] == guess and out["otherLayout"] == guess
    assert out["next"]["left"] == pytest.approx(91.2) and out["next"]["right"] == pytest.approx(100.8)
    assert out["second"] == 0, "a map a little small for its frame stays where the refit put it"


def test_the_grip_stays_half_on_its_own_card_under_a_tick():
    placing = _cut("obj-drag.js", "const box = next.getBoundingClientRect();", "grip.style.top = `${top}px`;")
    out = _run(
        """
const window = { addEventListener() {} };
const hide = () => {}, objTopAt = () => null;
function place(cardTall, tickAt) {
  let card = null;
  const grip = { offsetWidth: 28, offsetHeight: 28, style: {}, classList: { add() {} } };
  const rect = (left, top, w, h) => ({ left, top, width: w, height: h, right: left + w, bottom: top + h });
  const next = { getBoundingClientRect: () => rect(200, 100, 300, cardTall),
    querySelectorAll: () => (tickAt == null ? [] : [{ getBoundingClientRect: () => rect(206, tickAt, 20, 20) }]) };
  """
        + placing
        + """
  return [parseFloat(grip.style.left), parseFloat(grip.style.top)];
}
console.log(JSON.stringify([place(200, null), place(200, 108), place(44, 112)]));
"""
    )
    plain, ticked, short = out
    assert plain == [186, 114]
    assert ticked == [186, 132], "under the tick, still half out of its own card"
    assert short[0] == 170 and short[1] == 108, "no room under the tick: wholly outside"


def test_the_files_pane_has_its_outline_until_the_preview_draws():
    pane = _cut("library-docs-images.js", "applyLibraryMediaView.pane = ", "grid.after(outline);\n};")
    drawn = _cut("file-preview.js", "function drawn(images) {", "\n  }")
    out = _run(
        """
let held = null, libraryMediaKind = "files", files = [];
const setTimeout = () => 0, ensureModule = () => {};
const grid = { parentElement: { querySelector: () => held }, after: (el) => (held = el) };
const document = { createElement: () => ({ setAttribute() {}, remove() { held = null; } }) };
const applyLibraryMediaView = {};
"""
        + pane
        + """
const pane = { drawn() {} };
"""
        + drawn
        + """
const out = [];
applyLibraryMediaView.pane(grid, true); const first = held; applyLibraryMediaView.pane(grid, true);
out.push(held?.className, held === first);
applyLibraryMediaView.pane(grid, false); out.push(held);
applyLibraryMediaView.pane(grid, true); drawn([]); out.push(held);
applyLibraryMediaView.pane(grid, true); out.push(held);
console.log(JSON.stringify(out));
"""
    )
    assert out == ["skeleton file-pane-coming", True, None, None, None]


def test_appending_log_nodes_keeps_the_drawn_ones():
    fn = _cut("settings-log.js", "function appendLogNodes(el, cur, nodes) {", "\n  }\n")
    out = _run(
        fn
        + """
const node = (n) => ({ n, remove() { el.kids.splice(el.kids.indexOf(this), 1); } });
const all = [1, 2, 3, 4, 5].map(node);
const el = { kids: [], append(...k) { this.kids.push(...k); } };
const seen = (ok) => [ok, el.kids.map((k) => k.n).join("")];
el.kids = all.slice(0, 3);
const out = [seen(appendLogNodes(el, [...el.kids], all.slice(1, 5)))];
out.push(seen(appendLogNodes(el, [...el.kids], [all[1], all[3], all[4]])));
out.push(seen(appendLogNodes(el, [...el.kids], [all[0], ...el.kids])));
out.push(seen(appendLogNodes(el, [], all)));
console.log(JSON.stringify(out));
"""
    )
    assert out == [[True, "2345"], [False, "2345"], [False, "2345"], [False, "2345"]]
