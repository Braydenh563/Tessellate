"""L-whiteboard-137: a connector is a link, never an item, however its JSON is spaced.

The server stores sketch data with Python's `json.dumps` (`"type": "link-arrow"`, a
space after the colon); the client writes it with `JSON.stringify` (no space). The
picker's count and the offline outbox's noun matched the text of the client's form
only, so a saved and reloaded connector counted as a drawing. Run in node: the real
functions, a stub picker row.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

SERVER = json.dumps({"type": "link-arrow", "sourceId": "node:1", "targetId": "node:2"})
CLIENT = json.dumps({"type": "link-arrow", "sourceId": "node:1", "targetId": "node:2"}, separators=(",", ":"))
PEN = json.dumps({"type": "pen", "points": [[0, 0], [1, 1]]})


def _fn(text: str, name: str) -> str:
    match = re.search(rf"^function {re.escape(name)}\(.*?^}}\n", text, re.MULTILINE | re.DOTALL)
    assert match, f"{name} is gone"
    return match.group(0)


def _node(script: str) -> object:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    return json.loads(out)


def test_the_two_spacings_are_what_this_test_thinks() -> None:
    assert '"type": "link-' in SERVER and '"type":"link-' in CLIENT


def test_the_picker_count_leaves_out_a_connector_in_either_spacing() -> None:
    boards = frontend_text("whiteboard-boards.js")
    script = (
        _fn(frontend_text("whiteboard-clipboard.js"), "wbIsLinkSketch")
        + _fn(boards, "wbBoardCountWords")
        + _fn(boards, "wbSyncBoardCount")
        + "const opt = { value: '1', dataset: { title: 'Plan', kind: 'Board' }, textContent: '' };\n"
        "const document = { getElementById: () => ({ selectedOptions: [opt] }) };\n"
        "const window = { currentBoardId: 1 }; const wbIsMap = () => false;\n"
        f"const wbState = {{ nodes: [{{}}, {{}}], objects: [{{}}], sketches: [{{ data: {json.dumps(PEN)} }}, "
        f"{{ data: {json.dumps(SERVER)} }}, {{ data: {json.dumps(CLIENT)} }}] }};\n"
        "wbSyncBoardCount(); console.log(JSON.stringify(opt.textContent));\n"
    )
    assert _node(script) == "Board · Plan (4 items)"


def test_the_outbox_calls_a_held_connector_a_link_in_either_spacing() -> None:
    text = frontend_text("whiteboard-instances.js")
    noun = re.search(r'^const noun = .*?"board item"\);\n', text, re.MULTILINE | re.DOTALL)
    assert noun, "the outbox's noun is gone"
    script = (
        _fn(frontend_text("whiteboard-clipboard.js"), "wbIsLinkSketch")
        + "const holds = () => false; const OBJECT_NOUNS = {};\n"
        + noun.group(0)
        + f"console.log(JSON.stringify([{json.dumps(SERVER)}, {json.dumps(CLIENT)}, {json.dumps(PEN)}]"
        ".map((data) => noun({ create: true, kind: 'sketch', item: { data } }))));\n"
    )
    assert _node(script) == ["link", "link", "drawing"]


def test_no_board_file_matches_a_link_by_the_clients_spacing() -> None:
    """The class: `wbIsLinkSketch` is the one place that reads a sketch's type from its text."""
    from tests._app_js import all_js_text

    hits = [line.strip()[:120] for line in all_js_text().splitlines() if '"type":"link-' in line]
    assert not hits, hits
