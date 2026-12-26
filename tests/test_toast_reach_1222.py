"""A notice never lies on what is being used, and its button can be reached.

Measured on 2026-12-23: at 1024 a notice lay on a note's open menu (rows "Archive" and "Move to bin"), at 390 on the
Timeline's open Options, and in Settings the Undo sat faded under the pressed button for its whole life
(L-general-3360); from a note being written no key reached it (L-general-3300).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text, script_file_text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

STATUS = frontend_text("status.js")

HEAD = """
const el = (l, t, r, b, more = {}) => ({ getClientRects: () => [1], isConnected: true, matches: () => false, closest: () => null,
  contains: () => false, focus() { document.activeElement = this; }, querySelector: () => null, querySelectorAll: () => [],
  getBoundingClientRect: () => ({ left: l, top: t, right: r, bottom: b, width: r - l, height: b - t }), ...more });
const window = {}, listeners = {};
let innerWidth = 1024, innerHeight = 768;
const addEventListener = () => {};
const matchMedia = () => ({ matches: true });
//: The frame, then the task after it: both run at once here.
const afterFrames = (fn) => {
  const real = globalThis.setTimeout;
  globalThis.setTimeout = (run, ms) => (ms === undefined ? run() : real(run, ms));
  fn();
  globalThis.setTimeout = real;
};
const classes = new Set();
const card = el(717, 645, 1008, 723);
const box = el(717, 645, 1008, 723, { dataset: {}, children: [card], childElementCount: 1, style: { removeProperty() {} },
  classList: { contains: (c) => classes.has(c) } });
let found = {}, one = {};
const document = {
  addEventListener: (kind, fn) => (listeners[kind] ||= []).push(fn),
  activeElement: null, body: { dataset: { tab: "notes" } }, documentElement: { classList: { contains: () => false } },
  getElementById: (id) => (id === "toast-box" ? box : null),
  querySelector: (sel) => Object.entries(one).find(([k]) => sel.includes(k))?.[1] || null,
  querySelectorAll: (sel) => Object.entries(found).filter(([k]) => sel.includes(k)).flatMap(([, v]) => v),
};
"""


def _run(script: str):
    done = subprocess.run(["node", "-e", f"{HEAD}\n{script_file_text('toast-place.js')}\n{script}"], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_notice_moves_off_an_open_menu():
    got = _run("""found = { ".action-menu": [el(700, 363, 900, 740)] };
window.toastPlace(); console.log(JSON.stringify(box.style.top));""")
    #: Above the menu, with the gap: 363 - 8 - 78.
    assert got == "277px"


def test_a_notice_moves_off_a_dialogs_controls():
    """The dialog's own controls, not the page's under it."""
    got = _run("""const button = el(1000, 700, 1100, 732);
found = { ".modal-overlay": [el(0, 0, 1024, 768, { querySelectorAll: () => [button] })] };
window.toastPlace(); console.log(JSON.stringify(box.style.top));""")
    assert got == "614px"


def test_a_notice_in_settings_stays_by_its_corner():
    """The owner, 2026-12-23: over a page full of controls it climbed half way up the window. One step is taken; a
    longer climb is not, unless the control under it is the window's own."""
    got = _run("""const rows = (tops) => tops.map((t) => el(900, t, 1000, t + 32));
const seen = [];
const settings = (inside, outside = []) => {
  box.style.top = null;
  const page = { contains: (e) => inside.includes(e) };
  const modal = el(0, 0, 1024, 768, { id: "settings-modal", querySelector: () => page, querySelectorAll: () => [...inside, ...outside] });
  found = { ".modal-overlay": [modal] };
  window.toastPlace(); seen.push(box.style.top);
};
settings(rows([690]));
settings(rows([690, 610, 530, 450]));
settings(rows([610, 530]), rows([690]));
console.log(JSON.stringify(seen));""")
    assert got == ["604px", None, "604px"]


def test_a_faded_notice_keeps_its_time():
    got = _run("""let cleared = 0, set = 0; clearTimeout = () => { cleared += 1; }; setTimeout = (fn, ms) => { set = ms; return 7; };
const TOAST_LIFE_MS = 6000; card.toastTimer = 1;
classes.add("is-yielding"); window.toastPlace(); const held = [cleared, set];
classes.clear(); window.toastPlace(); console.log(JSON.stringify([held, set]));""")
    assert got == [[1, 0], 6000]


def test_the_key_goes_to_the_newest_notices_button_and_back():
    got = _run("""const editor = el(80, 80, 700, 600);
const button = (n) => el(900, n, 960, n + 30, { closest: () => box });
const [old, fresh] = [button(1), button(2)];
found = { ".toast:not": [el(0, 0, 9, 9, { toastBorn: 1, querySelector: () => old }), el(0, 0, 9, 9, { toastBorn: 2, querySelector: () => fresh })] };
document.activeElement = editor;
const went = window.toastPlace.go(), there = document.activeElement === fresh;
window.toastPlace.go();
console.log(JSON.stringify([went, there, document.activeElement === editor]));""")
    assert got == [True, True, True]


def test_the_key_is_a_shortcut_a_person_can_change():
    assert re.search(r'toast: \{ keys: "Alt\+T"', frontend_text("settings-wiring.js"))
    assert "toastPlace?.go()" in frontend_text("shortcut-run.js")


def test_the_count_of_older_notices_sits_on_the_newest_card():
    """It was a card of its own: two cards at rest, and a timerless one that faded the stack over any button."""
    layout = STATUS.split("function toastLayout", 1)[1].split("\nfunction ", 1)[0]
    assert "(live[0].querySelector(\":scope > .toast-actions\") || live[0].appendChild(toastActions())).append(open)" in layout
    assert "toast-more\"" not in STATUS


def test_a_toast_goes_beside_a_floating_panel_and_stays_where_there_is_no_room():
    """Measured in the app at 1600: the notice's right edge is at the panel's left, less the gap; before, it lay ghosted on the panel."""
    got = _run("""const seen = [];
for (const left of [600, 100]) {
  box.style.right = null;
  found = { "[role=dialog]": [el(left, 64, 1016, 700)] };
  window.toastPlace(); seen.push(box.style.right);
}
console.log(JSON.stringify(seen));""")
    assert got == ["432px", None]


def test_a_minimised_panel_holds_no_notice_off_its_corner():
    """The owner, 2026-12-23: the panel was minimised and the notice stayed in the middle. Minimised, it is hidden but
    keeps its box, so it has to be left out by name."""
    got = _run("""const asked = [];
const all = document.querySelectorAll;
document.querySelectorAll = (sel) => (asked.push(sel), all(sel));
window.toastPlace(); console.log(JSON.stringify(asked.filter((sel) => sel.includes("role=dialog") || sel.includes("modal-overlay["))));""")
    assert len(got) >= 2
    assert all(":not(" in sel and "[data-panel-min]" in sel for sel in got), got


def test_a_notice_is_placed_again_once_a_closed_panel_has_faded():
    got = _run("""const later = [];
globalThis.setTimeout = (fn, ms) => later.push([fn, ms]);
found = { "[role=dialog]": [el(600, 64, 1016, 700)] };
window.toastPlace(); const seen = [box.style.right];
found = { "[role=dialog]": [el(600, 64, 1016, 700)] };
listeners.click[0]({ type: "click", target: {} });
found = {}; box.style.removeProperty = (k) => { box.style[k] = null; };
later.forEach(([fn]) => fn()); seen.push(box.style.right);
console.log(JSON.stringify(seen));""")
    assert got == ["432px", None]
