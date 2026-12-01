"""L-general-94 (owner 2026-12-01): at 390 the Undo toast stood on y 667 to 780
and Settings' last switch (Hide the No model connected notices) on 740 to 803,
so a tap on the switch landed on the toast, which dismisses itself. The toast
stays where it is; Settings' scroller pads by the toast's reach from the window's
foot (inline, from `toastStack`), so every row can scroll above it. Measured after the
change at 390: switch 486 to 549, toast stack from 606, and the switch's centre
answers itself (a one-off Playwright sweep, not kept: the scratchpad is at its file cap)."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

NODE = shutil.which("node")


def _clear(top: int | None, inner: int = 844, width: int = 390) -> dict:
    """Run the real `toastClear` with a toast stack whose top edge is `top`."""
    src = frontend_text("status.js")
    start = src.index("function toastClear(")
    body = src[start : src.index("\n}\n", start)] + "\n}"
    script = (
        f"const top = {json.dumps(top)}; const innerHeight = {inner}; const innerWidth = {width}; const set = {{}};"
        "const box = { children: top === null ? [] : [{}], getBoundingClientRect: () => ({ top }) };"
        "const pane = { style: { setProperty: (k, v) => (set[k] = v) } };"
        'const $ = () => box; const document = { querySelector: () => pane };'
        + body
        + "\ntoastClear(); console.log(JSON.stringify(set));"
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_toast_at_the_foot_is_cleared_by_its_reach():
    want = "calc(var(--space-7) + 177px)"
    assert _clear(667) == {"padding-bottom": want, "scroll-padding-bottom": want}


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_toast_held_at_the_top_or_no_toast_or_a_wide_window_clears_nothing():
    for got in (_clear(80), _clear(None), _clear(667, width=1280)):
        assert got == {"padding-bottom": "", "scroll-padding-bottom": ""}


def test_the_stack_calls_it_on_every_change():
    src = frontend_text("status.js")
    assert 'if (box.id === "toast-box") toastClear();' in src
