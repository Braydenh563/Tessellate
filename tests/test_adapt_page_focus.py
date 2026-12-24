"""Source text run in node: what Settings, Learned from you draws and where focus is left (settings-controls-adapt.js),
over a few lines of stand-in DOM. Review of 2026-12-22: focus fell to <body> after Add and after "Suggest less
often" (the redraw replaces every row), and the style picker opened on the first choice, "Pirate talk", which was
not the style in use."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "settings-controls-adapt.js"
NODE = shutil.which("node")

PROBE = r"""
let active = null;
class Node_ {
  constructor(tag) { this.tag = tag; this.kids = []; this.dataset = {}; this.className = ""; this.on = {}; this.options = []; this.up = null; }
  get classList() {
    const all = () => this.className.split(" ");
    return { add: (c) => (this.className += " " + c), remove() {}, toggle() {}, contains: (c) => all().includes(c) };
  }
  append(...n) { for (const k of n) { k.up = this; this.kids.push(k); } }
  appendChild(n) { this.append(n); return n; }
  replaceChildren(...n) { if (this.holds(active)) active = null; this.kids = []; this.append(...n); }
  holds(n) { for (; n; n = n.up) if (n === this) return true; return false; }
  setAttribute() {}
  addEventListener(type, fn) { this.on[type] = fn; }
  add(option) { this.options.push(option); if (this.options.length === 1) this.value = option.value; }
  focus() { active = this; }
  click() { return this.on.click?.(); }
  is(part) {
    const [, tag, classes, attr] = part.match(/^([a-z0-9]*)((?:\.[\w-]+)*)(\[.*\])?$/);
    if (tag && tag !== this.tag) return false;
    if (classes && !classes.slice(1).split(".").every((c) => this.classList.contains(c))) return false;
    const data = attr?.match(/^\[data-(\w+)="(.*)"\]$/);
    return !data || this.dataset[data[1]] === data[2];
  }
  matches(selector) {
    return selector.split(",").some((one) => {
      const parts = one.trim().split(" ");
      if (!this.is(parts.pop())) return false;
      let at = this.up;
      while (parts.length && at) { if (at.is(parts.at(-1))) parts.pop(); at = at.up; }
      return !parts.length;
    });
  }
  querySelectorAll(selector) { return this.kids.flatMap((k) => [...(k.matches(selector) ? [k] : []), ...k.querySelectorAll(selector)]); }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
}
const make = (tag, className = "") => Object.assign(new Node_(tag), { className });
const host = make("div"), box = make("input"), note = make("p"), off = make("p"), told = make("div"), all = make("div");
const ids = { "adapt-sources": host, "pref-adapt-on": box, "adapt-status": note, "adapt-off-note": off, "told-style": told, "told-reset": all };
let words = [], menus = [], sent = [];
const data = () => ({ on: true, sources: [
  { id: "words", label: "Word suggestions", group: "writing", can_add: true, can_edit: true, can_remove: true, can_reset: true, choices: [],
    items: words.map((w) => ({ id: w, text: w, why: "", less: "Suggest less often" })) },
  { id: "style", label: "Answer style", group: "writing", can_add: true, choices: [{ value: "pirate", label: "Pirate talk" }], items: [] },
  { id: "filing", label: "Filing corrections", group: "", can_remove: true, choices: [], items: [] },
] });
const win = { SettingsControlsKit: { wire: () => ({ addEventListener() {} }), renderLearnedFromYou: async () => {} } };
require("vm").runInNewContext(require("fs").readFileSync(process.argv[1], "utf8"), {
  //: The real one (row-edit.js) also names the row; here it only draws the list.
  rowEdit: { row: (li) => li, fill: (list, rows) => list.replaceChildren(...rows) },
  window: win, $: (id) => ids[id], dashLayout: {}, pushUndo() {}, offerUndo() {}, encodeURIComponent, CSS: { escape: (s) => s },
  document: { createElement: (tag) => make(tag) },
  Option: function (label, value) { return { label, value }; },
  smallButton: (label, title, run) => { const b = make("button"); b.label = label; b.on.click = run; return b; },
  kebabMenu: (items) => { const wrap = make("span"); const opener = make("button", "kebab-opener"); wrap.append(opener); menus.push({ opener, items }); return wrap; },
  api: async () => ({}),
  apiJson: async (path, options) => {
    if (options?.method) sent.push(`${options.method} ${path}`);
    if (path === "/adapt") return data();
    if (options?.method === "POST" && path === "/adapt/words") words.push(JSON.parse(options.body).text);
    if (options?.method === "DELETE") words = words.filter((w) => path !== `/adapt/words/${w}`);
    if (path.endsWith("/adjust") && leaves) words = words.filter((w) => !path.includes(`/${w}/`));
    return { undo: "t" };
  },
});
let leaves = false;
const where = () => {
  if (!active) return "body";
  for (let n = active; n; n = n.up) {
    if (n.classList.contains("adapt-item")) return "row " + n.querySelector(".adapt-text").textContent;
    if (n.classList.contains("adapt-add")) return "add box";
  }
  return active.tag;
};
const wait = () => new Promise((done) => setTimeout(done, 20));
const pick = async (word, label) => {
  const li = host.querySelectorAll(".adapt-item").find((n) => n.querySelector(".adapt-text").textContent === word);
  const menu = menus.find((m) => m.opener === li.querySelector(".kebab-opener"));
  active = menu.opener;
  menu.items.find((row) => row.label.includes(label)).run();
  await wait();
};
(async () => {
  const out = {};
  await win.renderAdapt();
  // The picker sits with what it remembers since the three pages became one (L-ui-modernisation-2868).
  const picker = told.querySelector(".adapt-add select");
  out.picker = { value: picker.value, first: picker.options[0].label };
  told.querySelector(".adapt-add button").click();
  await wait();
  out.nothing = sent.filter((path) => path.startsWith("POST /adapt/style"));
  for (const [word, key] of [["standup", "add"], ["retro", "enter"], ["sprint", "add"]]) {
    const field = host.querySelector(".adapt-add input");
    field.value = word;
    if (key === "enter") field.on.keydown({ key: "Enter" });
    else host.querySelector(".adapt-add button").click();
    await wait();
    out[word] = where();
  }
  await pick("retro", "Suggest less often");
  out.stays = where();
  leaves = true;
  await pick("retro", "Suggest less often");
  out.goes = where();
  await pick("sprint", "Forget");
  out.removed = where();
  words = ["only"]; await win.renderAdapt();
  await pick("only", "Suggest less often");
  out.last = where();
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


def test_focus_stays_in_the_add_box_after_add_and_enter(run):
    assert run["standup"] == run["retro"] == run["sprint"] == "add box"


def test_focus_stays_on_the_row_that_was_changed(run):
    assert run["stays"] == "row retro"


def test_a_row_that_goes_leaves_focus_on_the_one_in_its_place_or_the_add_box(run):
    assert run["goes"] == "row sprint"
    assert run["removed"] == "row standup"  # the last row went, so the one before it
    assert run["last"] == "add box"


def test_the_style_picker_opens_on_no_choice(run):
    assert run["picker"] == {"value": "", "first": "Pick one"}
    assert run["nothing"] == []  # Add with nothing picked sends nothing
