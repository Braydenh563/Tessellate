"""Undo of a bulk board delete restores the boards that went (hunt 2026-12-22).

It took the first `deleted` boards of the ones ticked. When the first one was
refused, that list named a board still on the grid and missed one in the bin.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_undo_names_the_boards_that_were_deleted():
    source = frontend_text("library.js")
    start = source.index("async function bulkDeleteLibraryBoards() {")
    body = source[start : source.index("\n}\n", start) + 3]
    script = (
        """
const calls = [];
const lazyScript = async () => {};
const remindersStay = async () => "";
let step = null;
const libraryBoardsSelection = new Map([[1, { id: 1 }], [2, { id: 2 }], [3, { id: 3 }]]);
const apiJson = async (path, { method }) => { if (path === "/entries/1") throw new Error("busy"); calls.push(`${method} ${path}`); };
const confirmDialog = async () => true, toast = () => {}, toastAction = () => {}, loadLibrary = () => {}, settleUndoFromToast = () => {};
const nounCount = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`, renderLibraryBoardsGallery = () => {};
const GO_TO_BIN = { label: "Go to bin", run: () => {}, promise: () => "" };
const pushUndo = (label, undo) => (step = { label, undo });
"""
        + body
        + """
(async () => {
  await bulkDeleteLibraryBoards();
  calls.length = 0;
  await step.undo();
  console.log(JSON.stringify({ calls, label: step.label }));
})();
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == {
        "calls": ["POST /entries/2/restore", "POST /entries/3/restore"],
        "label": "Deleted 2 boards",
    }
