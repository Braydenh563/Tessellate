"""L-ui-modernisation-2866: a toast does not cover the focused field, the composer's Send or a surface's title.

`toast-place.js` (lazy) moves the toast box into free space; the band arithmetic runs in node here. Measured in the
app at 844x390, 720x450 and 390x844 on Chat: before, the notice sat over the chat's title at all three."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import script_file_text


def _top(calls: list[list]) -> list:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = f"""
const window = {{}};
const document = {{ addEventListener() {{}} }};
const addEventListener = () => {{}};
{script_file_text("toast-place.js")}
console.log(JSON.stringify({json.dumps(calls)}.map((args) => window.toastPlace.top(...args))));
"""
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)


#: A toast's own box, as [left, top, right, bottom], and the things it must not touch.
TITLE, INPUT = [80, 71, 200, 115], [80, 322, 700, 366]


def test_a_toast_clear_of_everything_stays_where_the_page_put_it():
    assert _top([[[348, 235, 828, 384], [TITLE], [56, 390], 8]]) == [None]


def test_a_toast_over_the_title_moves_under_it_and_stays_clear_of_the_composer():
    assert _top([[[182, 58, 662, 207], [TITLE, INPUT], [56, 390], 8]]) == [123]


def test_a_toast_over_the_composer_moves_above_it():
    assert _top([[[182, 250, 662, 399], [INPUT], [56, 390], 8]]) == [165]


def test_no_free_band_leaves_it_to_stepping_aside():
    assert _top([[[182, 58, 662, 320], [TITLE, INPUT], [56, 390], 8]]) == [None]


def test_something_beside_the_toast_is_not_in_its_way():
    assert _top([[[348, 58, 828, 207], [TITLE], [56, 390], 8]]) == [None]


def test_what_stands_on_a_page_waiting_unseen_is_not_in_its_way():
    """A page waits laid out until its first press (page-park.js), so its bars have boxes: on a phone's board every notice
    stood 160px up, over the topic, clear of Chat's composer and Notes' Save row (wbphone sweep, 2026-12-27)."""
    rect = script_file_text("toast-place.js").split("const rect = (el) => {", 1)[1].split("};", 1)[0]
    assert '!el.closest?.(".tab-page.hidden")' in rect
    lift = script_file_text("status.js").split("function toastLift(", 1)[1].split("\n}\n", 1)[0]
    assert "!foot?.checkVisibility()" in lift
    assert '!composer.closest(".tab-page.hidden")' in script_file_text("clock-panel.js")
    assert '".tab-page:not(.hidden) .chat-dock"' in script_file_text("panel-movable.js")
    assert "const typed = (el) => el.checkVisibility()" in script_file_text("screensaver-control.js")


def test_the_page_toast_box_asks_for_it():
    assert 'lazyScript?.("/js/toast-place.js")' in script_file_text("status.js")


def test_a_toast_moves_off_an_open_note_editors_save_row():
    """Audit 1222 (b3, a3): "Meeting started" sat on Save changes at 1440x900, 390x844 and 720x450."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = f"""
const el = (l, t, r, b) => ({{ getClientRects: () => [1], getBoundingClientRect: () => ({{ left: l, top: t, right: r, bottom: b, width: r - l, height: b - t }}) }});
const card = el(944, 755, 1424, 855);
const box = Object.assign(el(944, 755, 1424, 855), {{ dataset: {{}}, children: [card], childElementCount: 1, style: {{ removeProperty() {{}} }} }});
const foot = el(300, 810, 1100, 842);
const window = {{}};
const document = {{
  addEventListener() {{}},
  activeElement: null,
  body: {{ dataset: {{ tab: "notes" }} }},
  documentElement: {{ classList: {{ contains: () => false }} }},
  getElementById: (id) => (id === "toast-box" ? box : null),
  querySelector: () => null,
  querySelectorAll: (sel) => (sel.includes(".note-edit-foot") ? [foot] : []),
}};
const addEventListener = () => {{}};
//: The frame, then the task after it: both run at once here.
const afterFrames = (fn) => {{
  const real = globalThis.setTimeout;
  globalThis.setTimeout = (run, ms) => (ms === undefined ? run() : real(run, ms));
  fn();
  globalThis.setTimeout = real;
}};
const innerHeight = 900;
const innerWidth = 1440;
{script_file_text("toast-place.js")}
window.toastPlace();
console.log(JSON.stringify(box.style.top ?? null));
"""
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    #: Above the row, with the gap: 810 - 8 - 100.
    assert json.loads(out) == "702px"


def test_a_row_the_browser_is_not_drawing_is_never_asked_for_its_box():
    """Each box asked of a row skipped by `content-visibility` lays that row out: 29 passes in one Appearance press."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = f"""
let asked = [];
const control = (name, drawn) => ({{
  checkVisibility: () => drawn,
  getClientRects: () => (asked.push(name), [1]),
  getBoundingClientRect: () => ({{ left: 0, top: 0, right: 10, bottom: 10, width: 10, height: 10 }}),
}});
const box = {{
  dataset: {{}}, style: {{}}, matches: () => false, getBoundingClientRect: () => ({{ top: 0 }}),
  children: [control("toast", true)], classList: {{ contains: () => false }},
}};
const modal = {{ id: "m", querySelectorAll: () => [control("shown", true), control("skipped", false)] }};
const document = {{
  addEventListener() {{}},
  getElementById: () => box,
  querySelectorAll: (sel) => (sel.startsWith(".modal-overlay") ? [modal] : []),
  activeElement: null,
}};
const window = {{}};
const innerWidth = 1920, innerHeight = 1080;
const addEventListener = () => {{}};
//: The frame, then the task after it: both run at once here.
const afterFrames = (fn) => {{
  const real = globalThis.setTimeout;
  globalThis.setTimeout = (run, ms) => (ms === undefined ? run() : real(run, ms));
  fn();
  globalThis.setTimeout = real;
}};
{script_file_text("toast-place.js")}
window.toastPlace();
console.log(JSON.stringify(asked));
"""
    asked = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)
    assert "shown" in asked and "skipped" not in asked


def _waiting(width: int, searching: bool, typing_in: str = "") -> list[bool]:
    """Which of a plain notice, an Undo and an error `toastPlace.wait` holds back."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = f"""
const window = {{}}, innerWidth = {width}, addEventListener = () => {{}};
const has = (...names) => {{
  const set = new Set(names);
  return {{ contains: (n) => set.has(n), toggle: (n, on) => (on ? set.add(n) : set.delete(n)) }};
}};
const document = {{ activeElement: {{ type: "{typing_in}" }}, addEventListener() {{}}, getElementById: () => ({{ classList: has({'' if searching else '"hidden"'}) }}) }};
{script_file_text("toast-place.js")}
const notes = [{{ classList: has() }}, {{ classList: has(), toastUndo: true }}, {{ classList: has("error") }}];
window.toastPlace.wait({{ children: notes }});
console.log(JSON.stringify(notes.map((n) => n.classList.contains("is-waiting"))));
"""
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)


def test_a_notice_waits_while_a_phone_is_searching():
    """ "3 reminders are due" stood on the first two results for as long as the search was open (L-ui-modernisation-12050)."""
    assert _waiting(390, searching=True) == [True, False, False]
    assert _waiting(390, searching=False) == [False, False, False]
    assert _waiting(390, searching=False, typing_in="search") == [True, False, False], "the constellation's own field"
    assert _waiting(390, searching=False, typing_in="text") == [False, False, False]
    assert _waiting(1440, searching=True) == [False, False, False]
    js = script_file_text("toast-place.js")
    assert "wait(box);" in js.split("function place()")[1], "asked every time a notice is placed"
