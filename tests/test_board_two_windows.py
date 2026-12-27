"""A board left open in one window is read afresh when it is looked at again.

The boards' BroadcastChannel reaches only the same browser's tabs. With words typed on a phone (or in the app's own
window beside a browser tab), moving that card on the board left open saved its old words back over them: every
board save sends the whole item.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _asks(**state) -> list:
    source = (JS_DIR / "whiteboard-history.js").read_text(encoding="utf-8")
    start = source.index("  function wbLookedAtAgain() {")
    body = source[start : source.index("\n  }\n", start) + 4]
    state = {"hidden": False, "shown": True, "dragging": False, "typing": False, **state}
    script = (
        f"const s = {json.dumps(state)}, asked = [], window = {{ currentBoardId: 3 }};\n"
        "const view = { getClientRects: () => (s.shown ? [1] : []), contains: (el) => Boolean(el) };\n"
        "const document = { hidden: s.hidden, activeElement: { closest: () => (s.typing ? {} : null) } };\n"
        "const $ = () => view, wbGesture = s.dragging ? { move: true } : null;\n"
        "const wbChangeFromElsewhereSoon = (board, from) => asked.push([board, from]);\n"
        f"{body}\nwbLookedAtAgain();\nconsole.log(JSON.stringify(asked));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_board_looked_at_again_is_read_and_never_under_a_drag_or_a_box_being_typed_in():
    assert _asks() == [[3, "Another window"]]
    for state in ({"hidden": True}, {"shown": False}, {"dragging": True}, {"typing": True}):
        assert _asks(**state) == [], state
