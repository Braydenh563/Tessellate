"""Source text: the drag runs inside d3 gestures no unit test drives, so the decision is run in node.

A press on an unselected grouped item that turns into a drag carries the whole group.

L-whiteboard-128 blind test: pressing a grouped rectangle and dragging moved only it (rect 250 to
150, the circle in its group stayed at 300); a click first, then the drag, moved both. The click
took the group, the drag's first frame did not. Driven after the fix on a two-shape group: both
moved 100 px, and Ctrl held moved the rectangle alone.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _function(name: str) -> str:
    text = (JS / "whiteboard-stacking.js").read_text()
    start = text.index(f"  function {name}(")
    return text[start:text.index("\n  }\n", start) + 4]


def _run(selected: list[str], grouped: bool, ctrl: bool) -> dict:
    script = f"""
    const wbMultiSelection = new Set({json.dumps(selected)});
    const wbMultiKey = (k, id) => k + ":" + id;
    const WB_LIST_BY_KIND = {{ object: "objects" }};
    const wbState = {{ objects: [{{ id: 1 }}, {{ id: 2 }}] }};
    const wbGroupChain = () => {json.dumps(["g"] if grouped else [])};
    const clicks = [];
    const wbHandleItemClick = (k, id) => {{ clicks.push(id); wbMultiSelection.clear(); wbMultiSelection.add("object:1"); wbMultiSelection.add("object:2"); }};
    {_function("wbDragIsBulkMove")}
    {_function("wbDragStartsBulk")}
    const bulk = wbDragStartsBulk("object", 1, {{ ctrlKey: {json.dumps(ctrl)} }});
    console.log(JSON.stringify({{ bulk, clicks }}));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_a_press_on_an_unselected_grouped_item_takes_its_group():
    assert _run([], grouped=True, ctrl=False) == {"bulk": True, "clicks": [1]}


def test_ctrl_moves_the_member_alone():
    assert _run([], grouped=True, ctrl=True) == {"bulk": False, "clicks": []}


def test_an_ungrouped_item_and_a_held_selection_are_left_as_they_are():
    assert _run([], grouped=False, ctrl=False) == {"bulk": False, "clicks": []}
    assert _run(["object:1", "object:2"], grouped=True, ctrl=False) == {"bulk": True, "clicks": []}


def test_every_item_drag_decides_through_it():
    for name, kind in (("whiteboard-items-drag.js", "object"), ("whiteboard-render-more.js", "sketch"), ("whiteboard.js", "node")):
        # Reached as a property of wbDragIsBulkMove, so the shared scope does not grow (global-names ratchet).
        assert f'wbDragIsBulkMove.starts("{kind}", d.id, event.sourceEvent)' in (JS / name).read_text(), name
