"""Undo can be pressed after a note is binned from its menu (hunt 2026-12-22).

A toast steps aside for the focused control it covers. After a note is moved to
the bin the focus goes to the next row (or the empty page's own box), which on
a phone is where the toast stands: measured at 390, the toast was drawn at 0.12
and let taps through after 4 of 5 deletes, so its Undo could not be pressed.
A row or a landing place the finger did not reach by key is no control to clear.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _yields(is_place: bool, focus_visible: bool, more: bool = False) -> bool:
    js = frontend_text("status.js")
    start = js.index("function toastYield(")
    body = js[start : js.index("\n}\n", start)] + "\n}"
    script = f"""
const rect = (x, y, w, h) => ({{ left: x, top: y, right: x + w, bottom: y + h, width: w, height: h }});
const classes = new Set();
const pill = {{ classList: {{ contains: (c) => c === "toast-more" }}, getBoundingClientRect: () => rect(10, 560, 370, 44) }};
const button = {{ checkVisibility: () => true, getBoundingClientRect: () => rect(300, 570, 32, 32) }};
const box = {{ children: [{{ toastTimer: 1, getBoundingClientRect: () => rect(10, 610, 370, 110) }}, ...({json.dumps(more)} ? [pill] : [])], contains: () => false,
  classList: {{ remove: (c) => classes.delete(c), toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)) }} }};
const $ = (id) => (id === "toast-box" ? box : null);
const document = {{ body: {{}}, activeElement: null, querySelectorAll: () => [] }}, innerWidth = 390, innerHeight = 844;
const target = {{ closest: (sel) => (sel.startsWith("form") ? {{ querySelector: () => null, querySelectorAll: () => [button] }} : null), getBoundingClientRect: () => rect(13, 531, 360, 155),
  matches: (sel) => (sel === ":focus-visible" ? {json.dumps(focus_visible)} : {json.dumps(is_place)}) }};
{body}
toastYield(target);
console.log(JSON.stringify(classes.has("is-yielding")));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_row_focused_after_a_tap_leaves_the_toast_whole():
    assert _yields(is_place=True, focus_visible=False) is False


def test_a_row_the_keyboard_is_on_still_makes_the_toast_step_aside():
    assert _yields(is_place=True, focus_visible=True) is True


def test_a_control_still_makes_the_toast_step_aside():
    assert _yields(is_place=False, focus_visible=False) is True


def test_the_count_of_older_toasts_is_no_question_kept_up():
    """ "+1 more" has no timer, so it was read as a lasting toast and any button of
    the page's section under it dimmed the whole stack, the new Undo with it."""
    assert _yields(is_place=True, focus_visible=False, more=True) is False
