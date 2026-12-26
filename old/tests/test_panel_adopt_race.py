"""A panel opened between panel-movable.js and panel-edges.js loading is passed over, then adopted.

`panelAdopt` called `panelAdopt.rimWatch`, which panel-edges.js defines: a hover or focus in between threw
"panelAdopt.rimWatch is not a function" and left the panel marked movable with no grip.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

HARNESS = r"""
const vm = require("node:vm");
const fs = require("node:fs");
class Element {
  constructor(kind) {
    const marks = new Set();
    this.kind = kind; this.id = ""; this.dataset = {}; this.style = { setProperty() {}, removeProperty() {} };
    this.classList = { add: (c) => marks.add(c), remove: (c) => marks.delete(c), contains: (c) => marks.has(c), toggle() {} };
    this.kids = []; this.parentElement = null; this.watched = []; this.isConnected = true;
    this.offsetHeight = 28;
  }
  append(...all) { for (const k of all) { k.parentElement = this; this.kids.push(k); } }
  appendChild(k) { this.append(k); return k; }
  addEventListener(type) { this.watched.push(type); }
  setAttribute() {}
  matches() { return false; }
  closest(sel) { for (let el = this; el; el = el.parentElement) if (sel.startsWith("dialog") && el.kind === "dialog") return el; return null; }
  querySelector(sel) { return sel === ":scope > .dialog-head" ? this.kids.find((k) => k.kind === "head") || null : null; }
  querySelectorAll() { return []; }
  getBoundingClientRect() { return { left: 100, top: 100, width: 400, height: 300, right: 500, bottom: 400 }; }
  getClientRects() { return [this.getBoundingClientRect()]; }
}
const dialog = new Element("dialog");
const panel = new Element("card");
const head = new Element("head");
dialog.id = "sheet";
dialog.append(panel);
panel.append(head);
const ctx = {
  Element, document: undefined,
  getComputedStyle: () => ({ paddingRight: "0", paddingBottom: "0", display: "block", rowGap: "0" }),
  prefs: { get: (k, f = "") => f, setJSON: () => true },
  innerWidth: 1000, innerHeight: 800, matchMedia: () => ({ matches: true }),
  kebabMenu: () => new Element("menu"), setLabel() {},
};
ctx.window = ctx;
//: No `addEventListener`, so the files wire no document listeners; the calls are made by hand.
ctx.document = { querySelectorAll: () => [head], querySelector: () => null, createElement: (tag) => new Element(tag), body: new Element("body") };
vm.createContext(ctx);
const load = (file) => vm.runInContext(fs.readFileSync(file, "utf8"), ctx, { filename: file });
load(process.argv[1]);
ctx.panelId.kit.panelAdopt(panel);
const early = { marked: panel.classList.contains("panel-movable-on"), watched: panel.watched.length, grips: panel.kids.length - 1 };
load(process.argv[2]);
const late = { marked: panel.classList.contains("panel-movable-on"), watched: panel.watched.includes("pointermove"), grips: panel.kids.filter((k) => k.className === "panel-grip").length };
console.log(JSON.stringify({ early, late }));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")
def test_a_panel_touched_before_the_edges_file_is_adopted_when_it_loads():
    run = subprocess.run(
        ["node", "-e", HARNESS, str(JS / "panel-movable.js"), str(JS / "panel-edges.js")],
        capture_output=True, text=True, timeout=30,
    )
    assert run.returncode == 0, run.stderr[-2000:]
    out = json.loads(run.stdout)
    assert out["early"] == {"marked": False, "watched": 0, "grips": 0}
    assert out["late"] == {"marked": True, "watched": True, "grips": 1}
