"""L-whiteboard-2131: a 250-topic map opened in one 620 ms task at 4x CPU (objects, measure,
edges and framing back to back). A large map's open now draws in steps with a frame between
them; a render that arrives meanwhile finishes the held steps first, so none is lost or run twice.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

WB = frontend_text("whiteboard.js")


def _phases() -> str:
    start = WB.index("const wbPhases = ")
    return WB[start : WB.index("//: A render places every topic", start)]


def _run(objects: int, body: str) -> dict:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    script = (
        """
const log = [];
const box = { style: { visibility: "" } };
const wbInstances = { container: () => box };
const wbState = { objects: new Array(%d) };
globalThis.requestAnimationFrame = (fn) => setTimeout(() => { log.push("frame:" + (box.style.visibility || "shown")); fn(); }, 0);
const renderWhiteboardNow = () => {
  wbRenderRest();
  log.push("objects");
  for (const name of ["measure", "edges", "chrome"]) wbRenderStep(() => log.push(name));
};
"""
        % objects
        + _phases()
        + body
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(done.stdout)


def test_a_large_map_draws_one_step_per_frame_and_is_hidden_until_done():
    out = _run(200, "wbRenderPhased().then(() => process.stdout.write(JSON.stringify({ log, after: box.style.visibility })));")
    hidden = "frame:hidden"
    assert out["log"] == ["objects", hidden, "measure", hidden, "edges", hidden, "chrome", hidden], out
    assert out["after"] == ""


def test_a_small_map_draws_at_once():
    out = _run(10, "wbRenderPhased(); process.stdout.write(JSON.stringify({ log }));")
    assert out["log"] == ["objects", "measure", "edges", "chrome"]


def test_a_render_during_a_wait_finishes_the_held_steps_first_and_once():
    body = """
const open = wbRenderPhased();
setTimeout(() => { log.push("again"); renderWhiteboardNow(); }, 0);
open.then(() => process.stdout.write(JSON.stringify({ log: log.filter((l) => !l.startsWith("frame")) })));
"""
    out = _run(200, body)
    assert out["log"] == ["objects", "again", "measure", "edges", "chrome", "objects", "measure", "edges", "chrome"], out


def test_the_render_hands_its_later_steps_to_the_phases():
    render = WB[WB.index("function renderWhiteboard() {") :]
    render = render[: render.index("const WB_OBJECT_MIN_SIZE")]
    assert "wbRenderRest();" in render[:300]
    assert render.index("wbRenderStep(") < render.index("wbRenderMapEdges();")
    items = frontend_text("whiteboard-items.js")
    assert items.index("wbRenderStep(") < items.index("if (mapIndex) wbMeasureMapNodes(")
    after = frontend_text("whiteboard-render.js")
    after = after[after.index("function renderWhiteboardNow() {") :][:1200]
    assert after.index("wbRenderStep(") < after.index("wbRenderNavigator();")
    opening = WB[WB.index("async function openWhiteboardBoard(") :]
    assert opening.index("await wbRenderPhased();") < opening.index("wbRestoreOrFrameBoard(")


def test_the_settled_thumbnail_warms_styles_in_slices_before_it_draws():
    """The first export build forced the style of every culled topic in one go (477 ms of a
    4x task); read in slices first, the same build was 92 ms."""
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    export = frontend_text("whiteboard-export.js")
    start = export.index("async function wbThumbWarm(")
    warm = export[start : export.index("function wbExportPaint(", start)]
    script = (
        """
let slices = 0, read = 0;
const window = { requestIdleCallback: (fn) => { slices++; setTimeout(fn, 0); } };
const getComputedStyle = () => ({ get color() { read++; return ""; } });
const els = Array.from({ length: 50 }, () => ({ querySelector: () => null }));
const box = { querySelectorAll: () => els };
"""
        + warm
        + "wbThumbWarm(box).then(() => process.stdout.write(JSON.stringify({ slices, read })));"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(done.stdout) == {"slices": 3, "read": 50}
    flush = frontend_text("whiteboard-interchange.js")
    flush = flush[flush.index("async function wbThumbFlush(") :]
    assert flush.index("await wbThumbWarm(container);") < flush.index("container.offsetParent === null || String(") < flush.index('built = wbBuildExportSvg("board");')
