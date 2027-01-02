"""The page's list placeholders run in node, over boxes a test lays out by hand."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="node runs the shared functions")

#: `node([x, y, w, h], opts)` is an element; `page` is the tab the list is on. Timers and frame jobs wait
#: in `timers` and `jobs` until a test runs them; `reads` counts rectangles read.
_DOM = """
class DOMRect { constructor(x, y, w, h) { Object.assign(this, { left: x, top: y, width: w, height: h, right: x + w, bottom: y + h }); } }
const innerWidth = 1440, innerHeight = 800;
let store = {}, pref = {}, space = "all", reads = 0, timers = [], jobs = [], sizes = [];
const prefs = { get: (k, d) => pref[k] ?? d, json: (k, d) => store[k] || d, setJSON: (k, v) => { store[k] = JSON.parse(JSON.stringify(v)); } };
const activeSpaceId = () => space, pageArrives = { over: () => null }, resizeNextFrame = (job) => jobs.push(job);
const setTimeout = (f, ms, ...args) => timers.push([() => f(...args), ms]);
const window = {};
const afterFrames = () => {}, uiTiming = () => ({});
const observeSize = (el, job) => sizes.push([el, job]);
observeSize.stop = (el, job) => { sizes = sizes.filter((s) => s[1] !== job); };
const getComputedStyle = (el) => ({ backgroundColor: el.painted ? "rgb(1, 1, 1)" : "rgba(0, 0, 0, 0)", boxShadow: "none", borderTopWidth: "0px" });
let page = null;
function node([x, y, w, h], { cls = "", painted = true, kids = [], id = "" } = {}) {
  const has = (c) => el.className.split(" ").includes(c);
  const el = {
    id, className: cls, painted, style: {}, dataset: {}, scrollTop: 0, clientLeft: 0, clientTop: 0, children: [], parentElement: null,
    isConnected: true, ariaBusy: null, size: [x, y, w, h],
    get offsetTop() { return el.size[1]; }, offsetParent: null,
    get nextElementSibling() { const all = el.parentElement.children; return all[all.indexOf(el) + 1] || null; },
    get offsetWidth() { return el.size[2]; }, get offsetHeight() { return el.size[3]; },
    getBoundingClientRect() { reads += 1; return new DOMRect(...el.size); },
    getClientRects: () => (el.size[3] ? [1] : []),
    classList: { contains: has, add() {}, remove() {} },
    matches: (s) => s.split(", ").some((one) => has(one.slice(1))),
    closest: (s) => (s.startsWith("#tab-library") ? null : page),
    querySelectorAll(s) {
      if (s === "[data-passing]") return el.children.filter((c) => c.classList.contains("passing"));
      if (s === ":scope > *, :scope > * > *") return el.children.flatMap((c) => [c, ...c.children]);
      if (s === "img") return [];
      return el.children.filter((c) => c.matches(s.replace(":scope > ", "").split(":not")[0]));
    },
    querySelector: (s) => el.querySelectorAll(s)[0] || null,
    setAttribute(name) { if (name === "aria-busy") el.ariaBusy = "true"; },
    removeAttribute(name) { if (name === "aria-busy") el.ariaBusy = null; },
    appendChild(c) { c.parentElement = el; c.isConnected = true; el.children.push(c); return c; },
    remove() { el.parentElement.children = el.parentElement.children.filter((c) => c !== el); el.isConnected = false; },
    addEventListener() {},
  };
  for (const kid of kids) el.appendChild(kid);
  return el;
}
const document = { createElement: () => node([0, 0, 0, 0]), querySelector: () => null };
//: A list on a page: at [100, 200] unless told otherwise.
function onPage(kids, at = [100, 200, 600, 400], opts = {}) {
  const list = node(at, { id: "list", painted: false, kids, ...opts });
  page = node([0, 100, 1440, 800], { painted: false, kids: [list] });
  return list;
}
//: The rows arrive: the placeholders go, the caller draws, the idle moment comes.
function arrive(list, rows) {
  clearSkeletons(list);
  list.children = [];
  for (const row of rows) list.appendChild(row);
  timers.splice(0).forEach(([f, ms]) => ms === 1000 && f());
}
const drawn = (list) => list.children.filter((c) => c.className === "skeleton").map((c) => c.style);
"""


def _source() -> str:
    load = frontend_text("js/notes-list-load.js")
    memory = frontend_text("js/skeleton-memory.js") + load[load.index("const skeletonPlace = {};") : load.index("\n}\n", load.index("\nfunction clearSkeletons")) + 3]
    view = frontend_text("js/notes-list-view.js")
    tabs = frontend_text("js/navigation-tabs.js")
    box = tabs[tabs.index("function skeletonBox(") :].split("\n}\n", 1)[0] + "\n}\n"
    show = box + view[view.index("showSkeletons.most = ") : view.index("\n}\n", view.index("function showSkeletons(")) + 3]
    return show + memory


def run(script: str):
    """The script, after the page's own two functions; what it `console.log`s as JSON."""
    ran = subprocess.run(["node", "-e", _DOM + _source() + script], capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0, ran.stderr
    return json.loads(ran.stdout)
