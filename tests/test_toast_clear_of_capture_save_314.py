"""L-ui-modernisation-314: at 390 a Settings history Undo toast ("Theme: dark to light", 10 s,
371x113 at y 683 to 796) stood over Capture's Save (y 736 to 772), and its buttons took the click.
The page's own toast rules place the box by tab (above the tab bar, above the floating +); none
knew the capture foot. `toastLift` (status.js, beside `toastClear`) lifts the box on a phone so
its foot is one step above `#capture .capture-commit-row`, and gives the place back when the row
is gone or the toast is not at the foot."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

NODE = shutil.which("node")


def _lift(box_rect: dict | None, foot: dict | None, width: int = 390, inner: int = 844) -> dict:
    """Run the real `toastLift`; returns the inline `bottom` it left on the box ('' when none)."""
    src = frontend_text("status.js")
    start = src.index("function toastLift(")
    body = src[start : src.index("\n}\n", start)] + "\n}"
    script = (
        f"const boxRect = {json.dumps(box_rect)}; const footRect = {json.dumps(foot)};"
        f"const innerHeight = {inner}; const innerWidth = {width}; const inline = {{ bottom: '' }};"
        "const box = { children: boxRect ? [{}] : [], style: {"
        " setProperty: (k, v) => (inline[k] = v), removeProperty: (k) => (inline[k] = '') },"
        " getBoundingClientRect: () => boxRect };"
        "const row = footRect && { getClientRects: () => [footRect], getBoundingClientRect: () => footRect };"
        "const $ = () => box; const document = { querySelector: () => row };"
        + body
        + "\ntoastLift(); console.log(JSON.stringify(inline));"
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


COVERING = {"top": 683, "bottom": 796}
FOOT = {"top": 724, "bottom": 784}


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_toast_over_the_capture_foot_is_lifted_one_step_above_it():
    # 844 - 724 = 120 px from the window's foot to the row's top, plus a step.
    assert _lift(COVERING, FOOT)["bottom"] == "calc(120px + var(--space-2))"


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_toast_already_clear_of_the_foot_or_no_foot_or_a_wide_window_is_left_alone():
    clear = {"top": 560, "bottom": 600}
    for got in (_lift(clear, FOOT), _lift(COVERING, None), _lift(None, FOOT), _lift(COVERING, FOOT, width=1280)):
        assert got["bottom"] == ""


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_toast_held_at_the_top_is_left_alone():
    assert _lift({"top": 64, "bottom": 178}, FOOT)["bottom"] == ""


def test_the_stack_and_the_pages_that_move_the_foot_call_it():
    assert 'if (box.id === "toast-box") toastLift();' in frontend_text("status.js")
    assert "toastLift()" in frontend_text("navigation-tabs.js")
    assert "toastLift(true)" in frontend_text("navigation.js")  # a tab press: the surfaces' observers place their lifts
