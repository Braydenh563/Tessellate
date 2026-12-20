"""A paste over the server's limit says so in the app's words (L-whiteboard-142).

Copying 501 items and pasting them sent the request and showed the server's raw 422 text,
"The items can hold at most 500 items.", with no next step. The one maker behind paste,
duplicate and Alt-drag now stops before the request and names the limit and what to do.
"""

import json
import re
import shutil
import subprocess

import pytest

from tessellate.api.routes_board_library import MAX_PASTE_ITEMS
from tests._app_js import frontend_text

TEXT = frontend_text("whiteboard-gesture.js")


def _run(count: int) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    fn = re.search(r"^async function wbCreateCopies\(.*?^}\n", TEXT, re.MULTILINE | re.DOTALL)
    limit = re.search(r"^const WB_PASTE_MAX = \d+;\n", TEXT, re.MULTILINE)
    assert fn and limit
    script = (
        limit.group(0)
        + fn.group(0)
        + "const window = { currentBoardId: 1 }; const said = []; let sent = 0;\n"
        "const toast = (m, bad) => said.push([m, bad]); const voiceLine = () => 'x';\n"
        "const wbState = { objects: [], sketches: [] };\n"
        "const apiJson = async (u, o) => { sent += JSON.parse(o.body).items.length; return { objects: [], sketches: [] }; };\n"
        f"const items = Array.from({{ length: {count} }}, () => ({{ kind: 'object', payload: {{ kind: 'text', x: 0, y: 0 }} }}));\n"
        "wbCreateCopies(items, 10, 10).then((made) => console.log(JSON.stringify({ said, sent, made: made.length })));\n"
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=60)
    return json.loads(out.stdout)


def test_the_client_limit_is_the_servers() -> None:
    assert f"const WB_PASTE_MAX = {MAX_PASTE_ITEMS};" in TEXT


def test_a_paste_over_the_limit_is_stopped_with_a_next_step() -> None:
    out = _run(MAX_PASTE_ITEMS + 1)
    assert out["sent"] == 0 and out["made"] == 0
    assert out["said"] == [[f"Paste up to {MAX_PASTE_ITEMS} items at a time. Select fewer and try again.", "info"]]


def test_a_paste_at_the_limit_goes_through() -> None:
    out = _run(MAX_PASTE_ITEMS)
    assert out["sent"] == MAX_PASTE_ITEMS and out["said"] == []
