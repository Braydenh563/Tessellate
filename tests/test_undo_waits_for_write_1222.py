"""Source text: the functions are lifted out of the page's scripts and run in node, as no browser runs in this suite.

Ctrl+Z pressed straight after an act takes back that act, not the one before it.

A write that redraws the list registered its Undo only after the redraw. On a
notebook of 5,000 notes that is long enough to press Ctrl+Z in, and the press
took back whatever was on top of the stack: found by scripts/soak.js, where a
note stayed in the bin and the theme was changed instead.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HARNESS = r"""
const undoStack = [], redoStack = [], taken = [];
const pushUndo = (label) => undoStack.push(label);
async function performUndoNow() { taken.push(undoStack.pop()); }
async function performRedoNow() {}
let drawn;
const toastHost = () => ({ children: [] });
const refreshEntriesNow = () => new Promise((done, fail) => { drawn = { done, fail }; });
%(source)s
const tick = () => new Promise((r) => setTimeout(r, 5));
(async () => {
  pushUndo("theme");
  const act = (async () => { await refreshEntries([1]).catch(() => {}); await null; await null; pushUndo("bin"); })();
  const press = performUndo();
  await tick();
  const early = taken.length;
  drawn.%(how)s(new Error("no list"));
  await act; await press;
  process.stdout.write(JSON.stringify({ early, taken, undoStack }));
})();
"""


def _function(name: str, text: str) -> str:
    match = re.search(rf"^(?:async )?function {name}\(.*?^\}}", text, re.S | re.M)
    assert match, f"{name} is gone"
    return match.group(0)


@pytest.mark.parametrize("how", ["done", "fail"])
def test_undo_waits_for_the_list_an_act_is_still_redrawing(how):
    status = (JS / "status.js").read_text(encoding="utf-8")
    queue = re.search(r"^const historyQueue = .*?;$", status, re.M).group(0)
    turn = _function("historyTurn", status) if "function historyTurn(" in status else ""
    source = "\n".join([queue, turn, _function("performUndo", status),
                        _function("refreshEntries", (JS / "notes-list-load.js").read_text(encoding="utf-8"))])
    got = subprocess.run(["node", "-e", HARNESS % {"source": source, "how": how}],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(got) == {"early": 0, "taken": ["bin"], "undoStack": ["theme"]}


def test_a_binned_note_can_be_taken_back_before_its_row_has_faded():
    body = _function("binNoteWithUndo", (JS / "note-cards-late.js").read_text(encoding="utf-8"))
    assert body.index("pushUndo(") < body.index("await faded")
