"""Source text: that the hidden board's CSS names no inherited property is read from the
stylesheet; the harm is time only, which the map budgets measure.

L-whiteboard-2131: a 250-topic map opened in one 620 ms task at 4x CPU (objects, measure,
edges and framing back to back). A large map's open now draws in steps with a break between
them; a render that arrives meanwhile finishes the held steps first, so none is lost or run twice.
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


def _run(objects: int, body: str, kind: str = "map") -> dict:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    script = (
        """
const log = [];
const classes = new Set();
const box = { classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), contains: (c) => classes.has(c) } };
const seenAs = () => (box.classList.contains("wb-drawing") ? "hidden" : "shown");
const wbInstances = { container: () => box };
const wbState = { objects: new Array(%d) };
const wbIsMap = () => %s;
const renderWhiteboard = { parts: {} };
const wait = globalThis.setTimeout;
globalThis.setTimeout = (fn, ms) => wait(() => { if (ms === 0) log.push("wait:" + seenAs()); fn(); }, ms);
const renderWhiteboardNow = () => {
  phases.rest();
  log.push("objects");
  for (const name of ["measure", "edges", "chrome"]) phases.step(() => log.push(name));
};
"""
        % (objects, "true" if kind == "map" else "false")
        + _phases()
        + "const phases = renderWhiteboard.parts.phases;\n"
        + body
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(done.stdout)


def test_a_large_map_draws_one_step_per_task_and_is_hidden_until_done():
    out = _run(200, "phases.open().then(() => process.stdout.write(JSON.stringify({ log, after: seenAs() })));")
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


def test_a_large_board_builds_a_slice_of_its_items_per_task_then_all_of_them():
    """1,501 items were one 1,359ms task at 4x CPU; a plain board was not stepped at all."""
    body = """
const seen = [];
const inner = phases.rest;
phases.rest = function () { seen.push(this.upTo === Infinity ? "all" : this.upTo); return inner.call(this); };
phases.open().then(() => process.stdout.write(JSON.stringify({ seen, upTo: phases.upTo === Infinity, after: seenAs() })));
"""
    out = _run(700, body, kind="board")
    assert out == {"seen": [200, 400, 600, "all"], "upTo": True, "after": "shown"}
    assert "(wbState.objects || []).slice(0, renderWhiteboard.parts.phases.upTo)" in frontend_text("whiteboard-items.js")


def test_a_second_open_takes_the_slices_over():
    body = """
const first = phases.open();
wbState.objects = new Array(10);
phases.opening = {};
phases.upTo = Infinity;
first.then(() => process.stdout.write(JSON.stringify({ upTo: phases.upTo === Infinity, draws: log.filter((l) => l === "objects").length })));
"""
    out = _run(5000, body, kind="board")
    assert out["upTo"] and out["draws"] <= 3, out


def test_a_small_map_draws_at_once():
    out = _run(10, "phases.open(); process.stdout.write(JSON.stringify({ log }));")
    assert out["log"] == ["objects", "measure", "edges", "chrome"]


def test_a_render_during_a_wait_finishes_the_held_steps_first_and_once():
    body = """
const open = phases.open();
wait(() => { log.push("again"); renderWhiteboardNow(); }, 0);
open.then(() => process.stdout.write(JSON.stringify({ log: log.filter((l) => !l.startsWith("wait")) })));
"""
    out = _run(200, body)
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
    assert opening.index("parts.phases.open();") < opening.index("wbRestoreOrFrameBoard(")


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
