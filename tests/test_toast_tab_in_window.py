"""Undo in a toast is reached by Tab while a window is open, and the window still holds the focus.

The window's Tab trap wrapped from its last control to its first, so `#toast-box`, outside the window, was
never a stop: only Ctrl+Z or the pointer reached a toast's Undo (theme tester, 2026-12-27).
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

WIRING = frontend_text("settings-wiring.js")


def _walk(keys: list[bool], start: str) -> list[str]:
    """Where focus lands after each Tab (True is Shift+Tab) in a window of `a`, `b` with a toast's `undo`, `x`."""
    at = WIRING.index('document.addEventListener("keydown", (e) => {\n  if (e.key !== "Tab") return;')
    trap = WIRING[at : WIRING.index("\n});\n", at) + 5]
    script = f"""
const made = (name) => ({{ name, checkVisibility: () => true, focus() {{ document.activeElement = this; }} }});
const inside = [made("a"), made("b")], notes = [made("undo"), made("x")];
let run;
const document = {{ activeElement: null, addEventListener: (k, fn) => (run = fn),
  querySelectorAll: (s) => (s.includes("#toast-box") ? notes : []) }};
const overlay = {{ querySelectorAll: () => inside, contains: (el) => inside.includes(el) }};
const activeOverlay = () => overlay;
{trap}
document.activeElement = [...inside, ...notes].find((el) => el.name === {json.dumps(start)});
const seen = [];
for (const shiftKey of {json.dumps(keys)}) {{
  let stopped = false;
  run({{ key: "Tab", shiftKey, preventDefault: () => (stopped = true) }});
  if (!stopped) {{ // the browser's own step, in page order
    const all = [...inside, ...notes];
    document.activeElement = all[all.indexOf(document.activeElement) + (shiftKey ? -1 : 1)];
  }}
  seen.push(document.activeElement.name);
}}
console.log(JSON.stringify(seen));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_tab_goes_through_the_notice_and_back_into_the_window():
    assert _walk([False, False, False, False], "a") == ["b", "undo", "x", "a"]


def test_shift_tab_walks_the_same_ring_backwards():
    assert _walk([True, True, True, True], "a") == ["x", "undo", "b", "a"]
