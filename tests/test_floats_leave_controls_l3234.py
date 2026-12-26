"""L-general-3234: back to top and the companion can cover a control.

Measured over a scroll of each tab: the arrow rested on a note card's "More
actions" in 9 of 10 places at 1024 px, and after a tab switch the companion
stood on the new page's buttons for about a second. The arrow now rises off a
small control once the scroll rests; the companion looks at 300 ms, not 900.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


def _lifted(controls: list[dict], hover: bool = False, count: bool = False):
    """Where the arrow (44 px, its top at y=500) comes to rest over `controls`, each {top, bottom, width}."""
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    source = frontend_text("navigation-late.js")
    at = source.index("function restScrollTop(")
    fn = source[at : source.index("\n}\n", at) + 3]
    script = f"""
const controls = {json.dumps(controls)};
const button = {{ offsetLeft: 900, offsetTop: 500, offsetHeight: 44, style: {{ translate: "0 -12px", pointerEvents: "" }}, matches: () => {json.dumps(not hover)}, contains: (el) => el === button }};
const document = {{ elementFromPoint: (x, y) => {{
  if (button.style.pointerEvents !== "none") return button;
  const hit = controls.find((c) => y >= c.top && y <= c.bottom);
  globalThis.tests = (globalThis.tests || 0) + 1;
  return {{ closest: () => (hit ? {{ offsetWidth: hit.width, getBoundingClientRect: () => hit }} : null) }};
}} }};
{fn}
restScrollTop(button);
if (button.style.pointerEvents) throw new Error("the arrow no longer takes a press");
console.log(JSON.stringify([button.style.translate, globalThis.tests || 0]));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    lift, tests = json.loads(out.stdout)
    return tests if count else lift


def test_the_arrow_rises_off_a_small_control_and_comes_back_down():
    assert _lifted([{"top": 510, "bottom": 540, "width": 32}]) == "0 -36px"
    assert _lifted([]) == ""


def test_a_control_is_cleared_by_its_box_not_by_climbing_to_it():
    # L-general-6366: a hit test is 6 ms at 4x on a large page. A tall control under the arrow is one jump, not nine climbs.
    tall = [{"top": 440, "bottom": 540, "width": 32}]
    assert _lifted(tall) == "0 -108px"
    assert _lifted(tall, count=True) <= 12


def test_a_row_as_wide_as_the_page_does_not_move_it():
    assert _lifted([{"top": 510, "bottom": 540, "width": 800}]) == ""


def test_it_stays_put_with_nowhere_clear_or_the_pointer_on_it():
    assert _lifted([{"top": 0, "bottom": 900, "width": 32}]) == ""
    assert _lifted([{"top": 510, "bottom": 540, "width": 32}], hover=True) == "0 -12px"


def test_the_companion_looks_soon_after_a_tab_switch():
    views = frontend_text("avatars-views.js")
    assert views.count("setTimeout(queueNameMarkBuddyCheck, 300)") == 2
    assert "queueNameMarkBuddyCheck, 900" not in views
