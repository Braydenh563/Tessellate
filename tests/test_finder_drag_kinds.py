"""The owner 2026-12-13, "why can I drag files in the find anything but nothing else": a Find anything
row carries the key the object drag reads (`data-obj`) for every kind the app can take a drop of, the
kind a drop target knows (a code file, a study set and a meeting are a document and a note), and for
no other kind (an action, a saved search, a chat)."""

from __future__ import annotations

import json
import subprocess

from tests._objmove_node import JS, needs_node

HITS = [
    {"kind": "note", "id": 1}, {"kind": "document", "id": 2}, {"kind": "diagram", "id": 3},
    {"kind": "board", "id": 4}, {"kind": "map", "id": 5}, {"kind": "image", "id": 6},
    {"kind": "file", "id": 7}, {"kind": "code", "id": 8}, {"kind": "code", "id": 9, "source": "snippets"},
    {"kind": "study", "id": 10}, {"kind": "meeting", "id": 11},
    {"kind": "chat", "id": 12}, {"kind": "view", "id": 13}, {"kind": "space", "id": 14},
    {"kind": "template", "id": 15}, {"kind": "reminder", "id": 16}, {"kind": "note"},
]


@needs_node
def test_every_kind_with_a_drop_target_has_a_drag_key_and_the_rest_have_none() -> None:
    src = (JS / "search-kinds.js").read_text(encoding="utf-8")
    body = "var finderState = {};\n" + src + f"\nprocess.stdout.write(JSON.stringify({json.dumps(HITS)}.map((h) => finderState.kinds.dragKey(h))));"
    proc = subprocess.run(["node", "-e", body], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr[-1500:]
    assert json.loads(proc.stdout) == [
        "note:1", "document:2", "diagram:3", "board:4", "map:5", "image:6", "file:7",
        "document:8", None, "document:10", "note:11", None, None, None, None, None, None,
    ]


def test_the_finder_row_writes_the_drag_key_not_its_own_kind() -> None:
    text = (JS / "find-box.js").read_text(encoding="utf-8")
    assert "finderState.kinds.dragKey(hit)" in text
    assert "obj: `${hit.kind}:${hit.id}`" not in text


def test_a_carried_row_can_reach_the_app_behind_the_finder_and_the_finder_closes_on_the_drop() -> None:
    css = (JS.parent / "css" / "objmove-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index("html.obj-dragging .finder-overlay {"):]
    assert "pointer-events: none" in rule.split("}")[0] and "!important" not in rule.split("}")[1]
    carry = (JS / "obj-carry.js").read_text(encoding="utf-8")
    assert 'getElementById("finder-overlay")' in carry and "finder-close" in carry
