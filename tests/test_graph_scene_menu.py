"""Source text: one test reads the page's wiring, which no stand-in runs; the rest run the file in node.

The Layout picker's Scenes are a grid of pictures of this notebook (graph-scene-menu.js).

The file runs here in node over a small stand-in page: what it draws, when, what it keeps, what the lock takes and
where the arrow keys go. Its look and the menu around it were measured in the running app.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

PAGE = r"""
const idle = [], events = {}, made = [], focused = [];
let freed = 0, closed = 0, lockHidden = true;
const tick = () => new Promise((r) => setTimeout(r));
class El {
  constructor(tag) {
    this.tag = tag; this.children = []; this.attrs = {}; this.className = ""; this.listeners = {};
    this.dataset = {}; this.textContent = ""; this.offsetTop = 0; this.clientWidth = 80; this.clientHeight = 60;
  }
  get classList() { const el = this; return { add: (c) => (el.className += " " + c), contains: (c) => el.className.split(" ").includes(c) }; }
  setAttribute(k, v) { this.attrs[k] = v; }
  append(...n) { for (const c of n) { if (c.parent) c.parent.children = c.parent.children.filter((o) => o !== c); c.parent = this; this.children.push(c); } }
  get nextSibling() { return this.parent?.children[this.parent.children.indexOf(this) + 1] || null; }
  replaceChildren(...n) { this.children = n; }
  addEventListener(k, f) { this.listeners[k] = f; }
  all() { return this.children.flatMap((c) => [c, ...c.all()]); }
  querySelectorAll(q) { return this.all().filter((c) => q.startsWith(".") ? c.classList.contains(q.slice(1)) : c.attrs.role === "option"); }
}
const menu = new El("div"), body = new El("body");
body.children = [menu];
globalThis.window = globalThis;
globalThis.graphLayout = { scenes: ["galaxy", "brain", "islands", "city", "spiral", "ocean"] };
const picker = new El("select");
picker.value = "city";
picker.options = graphLayout.scenes.map((value) => ({ value, hidden: false }));
globalThis.newLooks = null;
globalThis.prefs = { get: (key) => (key === "looks-new" ? newLooks : null) };
__LOOK__
globalThis.document = {
  documentElement: { dataset: { theme: "light" } },
  createElement: (tag) => new El(tag),
  getElementById: (id) => (id === "graph-layout" ? picker : { classList: { contains: () => lockHidden } }),
  addEventListener: (k, f) => (events[k] = f),
  querySelectorAll: (q) => body.querySelectorAll(q),
  querySelector: () => null,
};
window.requestIdleCallback = (f) => idle.push(f);
window.GraphCanvasKit = { gcTab: { epoch: 1, nodes: [1, 2, 3] }, s: { gcTokens: {} } };
window.Graph3d = { picture: (kind) => { made.push(kind); return kind === "city" ? null : new El("canvas"); }, pictureDone: () => freed++ };
globalThis.enhanceSelect = {};
globalThis.ensureModule = async () => true;
globalThis.focusMenuItem = (el) => focused.push(el.dataset.value);
globalThis.closeActionMenus = () => closed++;
const KINDS = ["galaxy", "brain", "islands", "city", "spiral", "ocean"];
const row = (value, top) => { const el = new El("button"); el.attrs.role = "option"; el.dataset.value = value; el.textContent = value; el.offsetTop = top; return el; };
function open(chosen = "force") {
  const label = new El("div");
  label.textContent = "Scenes";
  const rows = KINDS.map((kind, i) => row(kind, i < 3 ? 0 : 100));
  menu.className = "";
  menu.children = [];
  menu.append(row("force", 0), row("subway", 0), label, ...rows);
  enhanceSelect.groups.scenes(label, { value: chosen }, menu);
  const box = menu.children.at(-1);
  const tied = [box.attrs.role, box.attrs["aria-label"], box.children.length, menu.children.length];
  return { box, rows, tied, frames: () => rows.map((r) => r.children[0].children.length) };
}
async function moment() { const work = idle.shift(); if (work) work(); await tick(); }
async function drain() { await tick(); while (idle.length) await moment(); }
"""


def _run(body: str) -> object:
    source = (JS_DIR / "graph-scene-menu.js").read_text(encoding="utf-8")
    boot = (JS_DIR / "theme-boot.js").read_text(encoding="utf-8")
    look = boot[boot.index("const LOOK = {") : boot.index("\n};", boot.index("const LOOK = {")) + 3]
    script = PAGE.replace("__LOOK__", look) + source + f"\n(async () => {{ const out = {{}}; {body}\n process.stdout.write(JSON.stringify(out)); }})();"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout)


def test_the_menu_opens_first_and_a_picture_comes_each_idle_moment_then_the_memory_is_freed() -> None:
    out = _run("""
      const first = open();
      out.atOpen = made.length;
      out.tied = first.tied;
      out.names = first.rows.map((r) => r.children[1].textContent);
      await tick(); await moment(); out.one = made.length;
      await drain(); out.all = made.length; out.freed = freed; out.filled = first.frames();
      const again = open(); out.cached = again.frames(); await drain(); out.redrawn = made.length - out.all;
      window.GraphCanvasKit.gcTab.epoch = 2; const later = open(); out.stale = later.frames(); await drain();
    """)
    assert out["tied"] == ["group", "Scenes", 7, 3], "the rows move under the label that names them"
    assert out["atOpen"] == 0 and out["one"] == 1 and out["all"] == 6 and out["freed"] == 1
    assert out["names"] == ["galaxy", "brain", "islands", "city", "spiral", "ocean"]
    assert out["filled"] == [1, 1, 1, 0, 1, 1], "a picture that cannot be made leaves its box empty"
    assert out["cached"] == [1, 1, 1, 0, 1, 1] and out["redrawn"] == 1, "only the one with none is asked for again"
    assert out["stale"] == [0] * 6, "a changed map is drawn afresh"


def test_the_pictures_memory_goes_with_a_scene_in_use_too_and_a_closed_menu_draws_no_more() -> None:
    """The pictures have a painter of their own: kept because a scene was up behind the menu, nothing ever freed it."""
    out = _run("""
      open("galaxy"); await drain(); out.inUse = freed;
      window.GraphCanvasKit.gcTab.epoch = 2; made.length = 0; open(); await tick(); await moment();
      menu.className = "hidden"; await drain(); out.made = made.length; out.freed = freed;
    """)
    assert out == {"inUse": 1, "made": 1, "freed": 2}


def test_the_lock_drops_the_pictures_and_shuts_the_menu() -> None:
    out = _run("""
      const first = open(); await drain();
      document.querySelector = () => ({ closest: () => menu });
      lockHidden = false; events.lockscreen(); out.frames = first.frames(); out.closed = closed;
      lockHidden = true; made.length = 0; open(); await drain(); out.again = made.length;
    """)
    assert out == {"frames": [0] * 6, "closed": 1, "again": 6}


def test_left_and_right_move_by_one_and_up_and_down_by_a_row_leaving_at_the_edges() -> None:
    out = _run("""
      const { box, rows } = open();
      const press = (from, key) => {
        let kept = true;
        box.listeners.keydown({ target: rows[from], key, preventDefault: () => (kept = false), stopPropagation() {} });
        return kept ? null : focused.at(-1);
      };
      out.right = press(0, "ArrowRight"); out.down = press(1, "ArrowDown"); out.up = press(4, "ArrowUp");
      out.above = press(2, "ArrowUp"); out.before = press(0, "ArrowLeft"); out.below = press(4, "ArrowDown"); out.after = press(5, "ArrowRight");
      out.home = press(0, "Home");
    """)
    assert out == {"right": "brain", "down": "spiral", "up": "brain", "above": "subway", "before": "subway", "below": "force", "after": "force", "home": None}


def test_the_group_is_wired_named_and_walked() -> None:
    """Source text: the page's wiring, which no stand-in runs; the behaviour is above."""
    assert "enhanceSelect.groups?.[node.dataset.menuGroup]?.(label, select, menu)" in frontend_text("sheets-selects.js")
    assert ':scope > [role="group"] > [role="option"]' in frontend_text("menus.js"), "the menu's arrows reach the grid's rows"
    graph = (JS_DIR.parent / "surfaces" / "graph.html").read_text(encoding="utf-8")
    assert 'data-menu-group="scenes"' in graph
    bundle = re.search(r"(?m)^  graph: \[([^\]]*)\]", frontend_text("lazy-entries.js")).group(1)
    assert "/js/graph-scene-menu.js" in bundle


def test_the_way_back_is_the_layout_a_scene_was_opened_from():
    out = _run("""
const pick = (value) => { picker.value = value; picker.listeners.change(); return enhanceSelect.groups.scenes.before(); };
out.back = [enhanceSelect.groups.scenes.before(), pick("ocean"), pick("tree"), pick("city"), pick("brain")];
""")
    assert out["back"] == ["force", "force", "tree", "tree", "tree"]


def test_the_new_scenes_are_listed_once_asked_for_and_the_one_in_use_always() -> None:
    out = _run("""
const listed = () => { enhanceSelect.groups.scenes.before(); return picker.options.filter((o) => !o.hidden).map((o) => o.value); };
picker.value = "force"; out.off = listed();
picker.value = "city"; out.worn = listed();
newLooks = "on"; picker.value = "force"; out.on = listed();
""")
    assert out == {"off": ["galaxy", "brain"], "worn": ["galaxy", "brain", "city"], "on": ["galaxy", "brain", "islands", "city", "spiral", "ocean"]}
    graph = (JS_DIR.parent / "surfaces" / "graph.html").read_text(encoding="utf-8")
    assert re.findall(r'<option value="(\w+)" hidden>', graph) == ["islands", "city", "spiral", "ocean"], "off before the file has run"


def test_a_layout_set_without_a_change_is_the_way_back_too() -> None:
    """The tab puts the saved layout in the picker in silence: a scene opened next said Back to Web to someone on Tree."""
    out = _run("""
      picker.value = "tree"; open(); picker.value = "galaxy"; picker.listeners.change(); out.menu = enhanceSelect.groups.scenes.before();
      picker.value = "arc"; enhanceSelect.groups.scenes.before(); picker.value = "city"; out.tab = enhanceSelect.groups.scenes.before();
    """)
    assert out == {"menu": "tree", "tab": "arc"}
    graph = (JS_DIR / "graph.js").read_text(encoding="utf-8")
    assert "layoutSelect.value = layout;\n  enhanceSelect.groups?.scenes?.before();" in graph


def test_another_moment_of_the_time_slider_is_another_set_of_pictures() -> None:
    out = _run("""
      open(); await drain(); made.length = 0; open(); await drain(); out.same = made.filter((kind) => kind !== "city").length;
      window.GraphCanvasKit.gcTab.timeCutoff = 5; made.length = 0; open(); await drain(); out.moved = made.length;
    """)
    assert out == {"same": 0, "moved": 6}


def test_a_picture_that_fails_leaves_its_name_and_the_rest_still_come() -> None:
    out = _run("""
      const draws = window.Graph3d.picture;
      console.warn = () => {};
      window.Graph3d.picture = (kind) => { if (kind === "brain") throw new Error("no"); return draws(kind); };
      const { frames, rows } = open(); await drain(); out.frames = frames(); out.name = rows[1].children[1].textContent; out.freed = freed;
    """)
    assert out == {"frames": [1, 0, 1, 0, 1, 1], "name": "brain", "freed": 1}
