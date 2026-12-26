"""Source text: that the hidden board's CSS names no inherited property is read from the
stylesheet; the harm is time only, which the map budgets measure.

L-whiteboard-2131: a 250-topic map opened in one 620 ms task at 4x CPU (objects, measure,
edges and framing back to back). A large map's open now draws in steps with a break between
them; a render that arrives meanwhile finishes the held steps first, so none is lost or run twice.

L-whiteboard-180: past 150 items the building is split too, 40 items a task, the window's first;
the first press, key or wheel builds the rest at once.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent
WB = frontend_text("whiteboard.js")


def _phases() -> str:
    start = WB.index("renderWhiteboard.parts.phases = {")
    return WB[start : WB.index("\n};\n", start) + 4]


def _run(objects: int, body: str, kind: str = "map", window: int = 10**9, width: int = 1000) -> dict:
    """The phases object run by node on a board of `objects` text boxes, the first `window` of them
    in the window. `drawn` is what each render added."""
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    script = (
        """
const log = [];
const classes = new Set();
const box = { clientWidth: %d, clientHeight: 800, classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c),
  contains: (c) => classes.has(c) } };
const seenAs = () => (box.classList.contains("wb-drawing") ? "hidden" : "shown");
const wbInstances = { container: () => box };
const view = { classList: { remove: (c) => log.push("uncovered:" + c) }, querySelector: () => null };
const $ = () => view;
const wbState = { objects: Array.from({ length: %d }, (_, id) => ({ id })) };
const WB_LIST_BY_KIND = { object: "objects" };
const wbIsMap = () => %s;
const built = new Set(), drawn = [];
const wbItemElement = (kind, id) => (built.has(id) ? {} : null);
let wbItemBBox = (kind, item) => (item.id < %d ? { minX: 0, minY: 0, maxX: 1, maxY: 1 } : { minX: 9e6, minY: 0, maxX: 9e6, maxY: 1 });
const d3 = { zoomTransform: () => ({ invert: ([x, y]) => [x, y] }) };
const afterFrames = (fn) => wait(fn, 0);
let wbCullHeld = 0;
const culling = [];
const renderWhiteboard = { parts: {} };
const wbScheduleCull = () => log.push(wbCullHeld ? "cull:held" : "cull:free");
let batches = 3;
const wbRenderMapEdges = ({ most }) => (log.push("lines:" + most), --batches > 0);
const wait = globalThis.setTimeout;
globalThis.setTimeout = (fn, ms) => wait(() => { if (ms === 0) log.push("wait:" + seenAs()); fn(); }, ms);
const renderWhiteboardNow = () => {
  phases.rest();
  log.push("objects");
  const now = phases.drawn("object", wbState.objects).filter((o) => !built.has(o.id));
  for (const o of now) built.add(o.id);
  drawn.push(now.map((o) => o.id));
  culling.push(Boolean(wbCullHeld));
  for (const name of ["measure", "edges", "chrome"]) phases.step(() => log.push(name));
};
"""
        % (width, objects, "true" if kind == "map" else "false", window)
        + _phases()
        + "const phases = renderWhiteboard.parts.phases;\n"
        + body
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(done.stdout)


def test_a_large_map_draws_one_step_per_task_and_is_hidden_until_done():
    out = _run(100, "phases.open().then(() => process.stdout.write(JSON.stringify({ log, after: seenAs() })));")
    hidden = "wait:hidden"
    assert out["log"] == ["objects", hidden, "measure", hidden, "edges", hidden, "chrome", hidden], out
    assert out["after"] == "shown"


def test_hiding_a_board_on_its_way_changes_no_inherited_property():
    """`visibility` and `pointer-events` are inherited: flipping either on the container restyled
    every element on the board again (a 500-topic open, about 590 ms to 430 ms at 4x)."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules = [body for sel, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]*)\{([^{}]*)\}", css) if ".wb-drawing" in sel]
    assert any("opacity: 0;" in body for body in rules), rules
    assert any("content:" in body for body in rules), "no cover takes the pointer while the board is hidden"
    for body in rules:
        assert "pointer-events" not in body and "visibility" not in body, body
    assert "style.visibility" not in _phases()


_OPEN = """
const frames = [], seen = [];
phases.open(() => frames.push(built.size), () => seen.push(built.size)).then((got) => wait(() =>
  process.stdout.write(JSON.stringify({ got: got ?? null, drawn: drawn.map((d) => [d.length, d[0]]), frames, seen, after: seenAs(),
    held: phases.held, culling, cull: Boolean(wbCullHeld), log })), 20));
"""


def test_a_large_board_draws_its_window_first_a_slice_a_task_and_is_shown_once_the_window_is_drawn():
    """L-whiteboard-180: 300 items were built in one task. The last 130 are in the window here."""
    body = "const box0 = wbItemBBox;\nwbItemBBox = (kind, item) => box0(kind, { id: item.id >= 170 ? 0 : 999 });\n" + _OPEN
    out = _run(300, body, kind="board", window=1)
    assert [n for n, _ in out["drawn"]] == [40] * 7 + [20], out["drawn"]
    assert [first for _, first in out["drawn"]][:4] == [170, 210, 250, 0], out["drawn"]
    # Framed before anything is drawn (to know the window) and as the board is uncovered, after the window's 130.
    assert out["frames"] == [0, 160] and out["seen"] == [160], out
    assert out["got"] == "framed" and out["held"] is None and out["after"] == "shown"
    # Nothing is culled while it builds (a card hidden before it was painted has no size), and it is after.
    assert all(out["culling"]) and out["cull"] is False and out["log"].count("cull:free") == 1, out
    assert "uncovered:wb-opening" in out["log"]
    assert out["log"].index("wait:hidden") < out["log"].index("uncovered:wb-opening") < out["log"].index("wait:shown")


def test_a_large_map_is_built_a_slice_a_task_and_measured_once_at_the_end():
    out = _run(200, _OPEN)
    assert [n for n, _ in out["drawn"]] == [40] * 5 + [0], out["drawn"]
    assert [step for step in out["log"] if step in ("measure", "edges", "chrome")] == ["measure", "edges", "chrome"], out
    # The lines are built a batch a task between the measure and the step that would have built them all.
    at = [i for i, step in enumerate(out["log"]) if step.startswith("lines:40")]
    assert len(at) == 3 and out["log"].index("measure") < at[0] and at[-1] < out["log"].index("edges"), out["log"]
    assert out["got"] is None and out["frames"] == [] and out["after"] == "shown"
    assert "wait:shown" not in out["log"]
    assert all(out["culling"]) and out["cull"] is False, out


def test_a_board_of_150_items_opens_as_it_did():
    out = _run(150, _OPEN, kind="board")
    assert [n for n, _ in out["drawn"]] == [150], out["drawn"]
    assert out["got"] is None and out["frames"] == [] and out["seen"] == []


def test_a_press_during_a_staged_open_draws_the_rest_at_once_and_frames_the_board():
    body = """
const frames = [];
const open = phases.open(() => frames.push(built.size));
wait(() => { phases.finish(); log.push("finished:" + built.size + ":" + seenAs()); }, 0);
open.then((got) => wait(() => process.stdout.write(JSON.stringify({ got, frames, drawn: drawn.map((d) => d.length), log })), 20));
"""
    out = _run(1000, body, kind="board")
    assert "finished:1000:shown" in out["log"], out["log"]
    assert "cull:free" in out["log"] and "cull:held" not in out["log"], out["log"]
    assert out["drawn"] == [40, 960] and out["frames"] == [0, 1000] and out["got"] == "framed", out


def test_a_press_while_a_large_maps_lines_are_batched_draws_them_all_before_anything_reads_them():
    body = """
const open = phases.open();
const look = () => (log.some((l) => l.startsWith("lines")) ? (phases.finish(), log.push("pressed")) : wait(look, 0));
wait(look, 0);
open.then(() => wait(() => process.stdout.write(JSON.stringify({ log: log.filter((l) => !l.startsWith("wait")) })), 20));
"""
    log = _run(200, body)["log"]
    pressed = log.index("pressed")
    assert log.index("edges") < pressed and log.index("chrome") < pressed, log
    assert not [step for step in log[pressed:] if step.startswith("lines")] and log.count("edges") == 1, log


def test_another_open_stops_the_one_still_building():
    body = """
const first = phases.open(() => {});
wait(() => { phases.drop(); log.push("dropped"); }, 0);
first.then((got) => process.stdout.write(JSON.stringify({ got, draws: drawn.length, held: phases.held, cull: Boolean(wbCullHeld) })));
"""
    out = _run(5000, body, kind="board")
    assert out == {"got": "gone", "draws": 1, "held": None, "cull": False}, out


def test_a_small_map_draws_at_once():
    out = _run(10, "phases.open(); process.stdout.write(JSON.stringify({ log }));")
    assert out["log"] == ["objects", "measure", "edges", "chrome"]


def test_a_render_during_a_wait_finishes_the_held_steps_first_and_once():
    body = """
const open = phases.open();
wait(() => { log.push("again"); renderWhiteboardNow(); }, 0);
open.then(() => process.stdout.write(JSON.stringify({ log: log.filter((l) => !l.startsWith("wait")) })));
"""
    out = _run(100, body)
    assert out["log"] == ["objects", "measure", "again", "edges", "chrome", "objects", "measure", "edges", "chrome"], out


def test_the_render_hands_its_later_steps_to_the_phases():
    render = WB[WB.index("function renderWhiteboard() {") :]
    render = render[: render.index("const WB_OBJECT_MIN_SIZE")]
    assert "parts.phases.rest();" in render[:300]
    assert render.index("parts.phases.step(") < render.index("wbRenderMapEdges();")
    items = frontend_text("whiteboard-items.js")
    assert items.index("parts.phases.step(") < items.index("if (mapIndex) wbMeasureMapNodes(")
    after = frontend_text("whiteboard-render.js")
    after = after[after.index("function renderWhiteboardNow() {") :][:1200]
    assert after.index("parts.phases.step(") < after.index("wbRenderNavigator();")
    opening = WB[WB.index("async function openWhiteboardBoard(") :]
    assert opening.index("parts.phases.open(frame, showNow)") < opening.index('if (got !== "framed") frame();')


def test_the_settled_thumbnail_warms_styles_in_slices_before_it_draws():
    """The first export build forced the style of every culled topic in one go (477 ms of a
    4x task); read in slices first, the same build was 92 ms."""
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    export = frontend_text("whiteboard-export.js")
    start = export.index("wbExportPaint.warm = ")
    warm = export[start : export.index("//: A map topic", start)]
    script = (
        """
let slices = 0, read = 0;
const wbExportPaint = {};
const window = { requestIdleCallback: (fn) => { slices++; setTimeout(fn, 0); } };
const getComputedStyle = () => ({ get color() { read++; return ""; } });
const els = Array.from({ length: 50 }, () => ({ querySelector: () => null }));
const box = { querySelectorAll: () => els };
"""
        + warm
        + "wbExportPaint.warm(box).then(() => process.stdout.write(JSON.stringify({ slices, read })));"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(done.stdout) == {"slices": 3, "read": 50}
    flush = frontend_text("whiteboard-thumbs.js")
    flush = flush[flush.index("async function wbThumbFlush(") :]
    assert flush.index("await wbThumbStillDue(container, id, look)") < flush.index('built = wbBuildExportSvg("board");')
    # The styles, then "is it still this board on screen?", in one step of its own since 2026-12-24.
    due = frontend_text("whiteboard-thumbs.js")
    due = due[due.index("async function wbThumbStillDue(") : due.index("async function wbThumbFlush(")]
    assert due.index("await wbExportPaint.warm(container);") < due.index("container.offsetParent === null") < due.index("String(wbThumbBoardId()) === String(id)")
