"""A press on a map line selects its topic, so a bend grip behind a topic can be pressed (L-mindmap-8503).

A selected topic's grips are lifted over every topic; a line could not select it, so a grip dragged behind a
topic was out of reach from the line itself.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import script_file_text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

WAYPOINTS = script_file_text("whiteboard-map-waypoints.js")


def _press(move: int, on_grip: bool = False, tool: str = "select") -> list:
    at = WAYPOINTS.index("  function wbWireMapEdgeGestures(")
    wire = WAYPOINTS[at : WAYPOINTS.index("\n  }\n", at) + 4]
    script = f"""
const on = {{}}, picked = [];
let up;
const window = {{ currentTool: {json.dumps(tool)} }};
const document = {{ addEventListener: (k, fn) => (up = fn) }};
const hit = {{ addEventListener: (k, fn) => (on[k] = fn) }};
const wireLongPress = () => {{}}, wbMapCache = {{ defer: (fn) => fn() }}, selectWbItem = (kind, id) => picked.push([kind, id]);
{wire}
wbWireMapEdgeGestures(hit, 7);
on.pointerdown({{ button: 0, clientX: 10, clientY: 10, target: {{ closest: () => {json.dumps(on_grip)} || null }} }});
up?.({{ clientX: 10 + {move}, clientY: 10 }});
console.log(JSON.stringify(picked));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_press_on_a_line_selects_the_topic_it_leads_to():
    assert _press(0) == [["object", 7]]


def test_a_drag_a_grip_and_another_tool_select_nothing():
    assert _press(40) == []
    assert _press(0, on_grip=True) == []
    assert _press(0, tool="pan") == []
