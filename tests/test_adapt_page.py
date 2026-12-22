"""Source text run in node: one change on Settings, Adapt to me (settings-controls-adapt.js `adaptChange`).

The review of 2026-12-22: Undo and Redo left the home page on what it had read before them, and a change the server
refused from a menu said nothing."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "settings-controls-adapt.js"
NODE = shutil.which("node")

PROBE = """
const src = require("fs").readFileSync(process.argv[1], "utf8").replace("Object.assign(window, {", "Object.assign(window, { adaptChange,");
const win = { SettingsControlsKit: { wire: () => ({ addEventListener() {} }) } }, log = [], held = [];
const note = { classList: { remove() {} } };
let refuse = false;
require("vm").runInNewContext(src, {
  window: win, $: () => note,
  dashLayout: { home: { forget: () => log.push("forget") } },
  apiJson: async () => { if (refuse) throw new Error("No such item"); log.push("send"); return { undo: "t" }; },
  api: async (path) => log.push(path), pushUndo: (_l, undo, redo) => held.push(undo, redo), offerUndo: (_l, _m, undo, redo) => held.push(undo, redo),
});
(async () => {
  const redraw = async () => log.push("draw");
  const step = async (run) => { log.length = 0; await run(); return [...log]; };
  const out = {};
  out.change = await step(() => win.adaptChange("x", "DELETE", "/adapt/a/b", null, redraw));
  out.undo = await step(held[0]);
  out.redo = await step(held[1]);
  refuse = true;
  out.refused = await step(() => win.adaptChange("x", "DELETE", "/adapt/a/b", null, redraw));
  out.said = note.textContent;
  out.undos = held.length;
  console.log(JSON.stringify(out));
})();
"""


@pytest.fixture(scope="module")
def run():
    if not NODE:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, "-e", PROBE, str(JS)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_home_page_reads_again_after_a_change_its_undo_and_its_redo(run):
    assert run["change"] == ["send", "forget", "draw"]
    assert run["undo"] == ["/adapt/undo/t", "forget", "draw"]
    assert run["redo"] == ["send", "forget", "draw"]


def test_a_refused_change_says_why_and_leaves_no_undo(run):
    assert run["refused"] == [] and run["said"] == "No such item" and run["undos"] == 2
