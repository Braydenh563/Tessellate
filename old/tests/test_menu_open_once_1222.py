"""The owner's lag log, 2026-12-22: a menu's press spent its time in style and layout, never in its handler.

Traced at 2x, 4x CPU, 1,170 notes: a menu wired to escape its scroller was shown at home behind an inherited
`visibility`, measured, focused, and only then moved to the body, so every row was styled three times (the hero's menu,
349 elements a pass, 77 of the click's 128 ms). It leaves while it is still `display: none` now. Run in node.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

_DOM = """
const log = [];
globalThis.window = { innerWidth: 1200, innerHeight: 800 }; Object.assign(globalThis, window);
globalThis.getComputedStyle = () => ({ zIndex: "auto", flexDirection: "row" });
let watch; globalThis.MutationObserver = class { constructor(cb) { watch = cb; } observe() {} };
const classes = (names, el) => ({
  contains: (n) => names.has(n),
  add: (...n) => n.forEach((x) => { if (!names.has(x)) { names.add(x); el.said?.("+" + x); } }),
  remove: (...n) => n.forEach((x) => { if (names.delete(x)) el.said?.("-" + x); }),
  toggle(n, on) { this[on ? "add" : "remove"](n); },
});
const make = (name, names = []) => {
  const el = { name, parentElement: null, nextSibling: null, dataset: {}, isConnected: true, attrs: {},
    closest: () => null, querySelector: () => null, getAttribute: (k) => el.attrs[k] ?? null, setAttribute: (k, v) => { el.attrs[k] = v; },
    contains: (o) => o === el || o?.parentElement === el, focus() {},
    getBoundingClientRect: () => ({ left: 500, top: 100, right: 540, bottom: 130, width: 40, height: 30 }) };
  el.style = new Proxy({}, { set(o, k, v) { if ((o[k] ?? "") !== v) el.said?.(`${k}`); o[k] = v; return true; }, get: (o, k) => o[k] ?? "" });
  el.classList = classes(new Set(names), el);
  el.appendChild = (child) => { child.parentElement = el; child.said?.("to " + name); };
  return el;
};
const body = make("body"), wrap = make("wrap"), opener = make("opener"), row = make("row"), menu = make("menu", ["action-menu", "hidden"]);
globalThis.document = { body, activeElement: null };
opener.parentElement = wrap; menu.parentElement = wrap; row.parentElement = menu; menu.querySelector = () => row;
wrap.querySelector = (q) => (q === ".action-menu" ? menu : opener);
menu.said = (what) => log.push(what);
const box = menu.getBoundingClientRect; menu.getBoundingClientRect = () => { log.push("measured"); return box(); };
const nothing = () => {};
const closeActionMenus = nothing, wireEscapedMenuResize = nothing, afterFrames = nothing, afterMenuExit = nothing;
const fitActionMenuInWindow = () => log.push("fitted"), escapeMenuIfClipped = nothing, nearestScrollParent = () => wrap;
const menuFoot = () => 800, focusMenuItem = (el) => log.push("focused");
"""


def _fn(name: str) -> str:
    text = frontend_text("menus.js")
    start = text.index(f"function {name}(")
    return text[start : text.index("\n}\n", start) + 3]


def _open(setup: str = "") -> list[str]:
    names = ("openActionMenu", "wireEscapedActionMenu", "escapeMenuInto", "liftMenuToTopLayer", "sizeEscapedSelect", "menuLeftFor", "escapedMenuLift")
    src = _DOM + "".join(_fn(name) for name in names)
    src += f"wireEscapedActionMenu(wrap); {setup}; openActionMenu(menu, opener); watch(); console.log(JSON.stringify(log));"
    done = subprocess.run(["node", "-e", src], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_an_escaping_menu_moves_while_it_is_not_drawn_and_is_measured_once():
    log = _open()
    assert log.index("to body") < log.index("-hidden") < log.index("measured") < log.index("focused")
    assert log.count("to body") == log.count("measured") == 1
    assert "visibility" not in log and "fitted" not in log


def test_a_select_picks_its_side_from_the_same_measurement():
    log = _open("opener.closest = (q) => (q === '.select-shell' ? wrap : null)")
    assert log.count("measured") == 1 and "+action-menu-start" in log


def test_a_menu_in_the_phone_sheet_stays_there():
    log = _open("menu._inSheet = true")
    assert "to body" not in log and "+action-menu-escaped" not in log


def test_a_menu_something_else_shows_is_still_taken_out():
    text = _open("openActionMenu = () => { menu.classList.remove('hidden'); }")
    assert "to body" in text and "+action-menu-escaped" in text
