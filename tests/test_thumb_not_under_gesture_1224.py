"""The board's thumbnail is never drawn under a drag (2026-12-24, CI's 500 topic map budget).

The settled flush reads the items' styles a slice at a time; a drag begun meanwhile had the whole
drawing land in it. The real script runs here in node, with the browser parts it asks for stood in."""
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

STAND_IN = r"""
const fs = require("fs");
const heard = {}, timers = [], out = [];
const container = { offsetParent: {}, contains: (el) => el === "board" };
let observed, readStyles;
global.window = { currentBoardId: 5 };
global.document = {
  documentElement: { dataset: { mode: "dark" } }, visibilityState: "visible",
  getElementById: () => container,
  addEventListener: (type, fn) => (heard[type] ||= []).push(fn),
};
global.MutationObserver = class { constructor(fn) { observed = fn; } observe() {} };
global.setTimeout = (fn) => timers.push(fn);
global.clearTimeout = (id) => { if (id) timers[id - 1] = null; };
global.wbState = { nodes: [], sketches: [], objects: [{ id: 1 }] };
global.wbInstances = { container: () => container };
global.wbMapTheme = () => ({});
global.wbMapLevelLooks = { calm: () => false };
global.apiJson = async () => ({ stored: "old", fp: "new" });
global.api = async () => out.push("sent");
global.wbExportPaint = { warm: () => new Promise((r) => (readStyles = r)) };
global.wbBuildExportSvg = () => (out.push("drawn"), { svg: "", width: 100, height: 100 });
global.wbRasterizeSvg = async () => ({ type: "image/webp", size: 10 });
global.onSurface = (name, fn) => fn();
const say = (type, target) => (heard[type] || []).forEach((fn) => fn({ target }));
const rest = () => new Promise((r) => setImmediate(r));
const settle = async () => { for (const [i, fn] of timers.entries()) { if (fn) { timers[i] = null; fn(); } } await rest(); };
const read = async () => { readStyles(); await rest(); await rest(); };
"""


def _run(steps: str) -> list:
    script = STAND_IN + "eval(fs.readFileSync('frontend/js/whiteboard-thumbs.js', 'utf8'));\n"
    script += "(async () => {" + steps + "console.log(JSON.stringify(out)); })();"
    done = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_a_settled_board_is_drawn_once():
    assert _run("observed(); await settle(); await read();") == ["drawn", "sent"]


@pytest.mark.parametrize("moved", ["", "observed();"], ids=["held still", "moving"])
def test_a_drag_begun_meanwhile_waits_for_its_end(moved):
    drag = f"observed(); await settle(); say('pointerdown', 'board'); {moved} await read(); out.push('drag over');"
    assert _run(drag + "say('pointerup', 'board'); await settle(); await read();") == ["drag over", "drawn", "sent"]


def test_a_click_beside_the_board_does_not_hold_it():
    assert _run("observed(); await settle(); say('pointerdown', 'menu'); await read();") == ["drawn", "sent"]
