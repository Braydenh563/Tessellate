"""Source text: the page is a browser script, so its calls are read as text. L-whiteboard-108: a selection delete, Clear and the Undo of a bulk add are one request each.

Deleting 200 items sent 200 `DELETE`s in series (61 s under load), and a Ctrl+Z pressed meanwhile undid an
earlier edit. The routes are tested in test_whiteboard.py; this holds the page's side of it: the three doors
(Delete key, Clear, a history batch) go to `delete-many` / `restore-many`, never a loop of single calls, and
the history stays shut until the gesture's step is pushed.
"""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _fn(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    depth, at = 0, text.index(") {", start) + 2
    for end in range(at, len(text)):
        depth += {"{": 1, "}": -1}.get(text[end], 0)
        if depth == 0:
            return text[start : end + 1]
    raise AssertionError(name)


def test_delete_key_on_a_selection_sends_one_bulk_delete():
    body = _fn((JS / "whiteboard-bar.js").read_text(encoding="utf-8"), "deleteWbSelection")
    multi = body.split("if (!wbSelectedItem)")[0]
    assert "wbDeleteItems(" in multi
    assert not re.search(r"wbDelete(Sketch|Node|Object)\(", multi), "a loop of single deletes is the bug"


def test_clear_is_one_request_not_one_delete_per_item():
    body = _fn((JS / "whiteboard-clipboard.js").read_text(encoding="utf-8"), "wbClearBoard")
    assert "wbDeleteItems(" in body and "{ all: true }" in body
    assert 'method: "DELETE"' not in body


def test_the_bulk_delete_holds_the_history_until_its_step_is_pushed():
    items = (JS / "whiteboard-items.js").read_text(encoding="utf-8")
    body = _fn(items, "wbDeleteItems")
    assert "wbDeleting.add(" in body and "wbRecordGesture(" in body
    assert body.index("wbRecordGesture(") < body.index("wbDeleting.delete("), "released only after the gesture has pushed"
    assert "/whiteboard/items/delete-many" in body


def test_a_history_batch_takes_runs_of_creates_and_deletes_in_one_request():
    items = (JS / "whiteboard-items.js").read_text(encoding="utf-8")
    assert "wbBulkRunOf(pending)" in _fn(items, "wbTakeMoveRun")
    assert "wbApplyBulkRun(run)" in _fn(items, "wbApplyMoveRun")
    assert "/whiteboard/items/restore-many" in items and "/whiteboard/items/delete-many" in items
