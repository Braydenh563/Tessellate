"""Source text: the call sites in capture-save.js and the lazy stand-in list are read from the files; the figure itself runs in node.
L-general-1103 part 1: after a save the in-app companion says where the note was filed, with Move.
Run in node on the real file (the companion needs a browser); the wiring is read from source."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = r"""
const fs = require("fs");
global.window = global;
const spec = JSON.parse(process.argv[2]);
global.prefs = { json: (k, d) => d, setJSON: () => {} };
global.nmb = { keyAt: 0, afterClean: (f) => f() };
const said = []; const moved = [];
global.nameMarkSay = (b, text) => { said.push(text); b.bubble = mk(); b.querySelector = () => b.bubble; };
global.nameMarkBuddyActOff = (act) => spec.off === act;
global.nameMarkBuddyMenuOpen = () => !!spec.menu;
global.chooseNoteCategory = (ids, cur) => moved.push([ids, cur]);
global.document = { hidden: !!spec.hidden, getElementById: () => (spec.noBuddy ? null : buddy), createElement: () => mk() };
function mk() { const el = { children: [], classList: { contains: (c) => (spec.classes || []).includes(c) }, listeners: {}, remove() { el.gone = true; }, appendChild(c) { el.children.push(c); }, addEventListener(t, f) { el.listeners[t] = f; }, setAttribute() {} }; return el; }
const buddy = Object.assign(mk(), { isConnected: true, dataset: {} });
new Function(fs.readFileSync(process.argv[1], "utf8")).call(global);
const out = window.nameMarkBuddyFiled(spec.status, spec.id === undefined ? 7 : spec.id);
let chip = null;
if (buddy.bubble) { const row = buddy.bubble.children[0]; chip = row && row.children[0]; }
if (chip && spec.press) chip.listeners.click();
console.log(JSON.stringify({ out, said, moved, chip: chip && chip.textContent, bubbleGone: !!(buddy.bubble && buddy.bubble.gone) }));
"""


def _run(status, **spec):
    out = subprocess.run(
        ["node", "-e", RUNNER, str(ROOT / "frontend/js/companion-remark.js"), json.dumps({"status": status, **spec})],
        capture_output=True, text=True, check=True, timeout=30,
    )
    return json.loads(out.stdout)


node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
FILED = {"id": 7, "category": "Work", "filed_by": "ai", "filing_state": "done"}


@node
def test_a_filed_note_is_named_with_a_move_that_opens_the_category_sheet():
    got = _run(FILED, press=True)
    assert got["out"] is True and got["said"] == ["Filed under “Work”."]
    assert got["chip"] == "Move" and got["moved"] == [[[7], "Work"]] and got["bubbleGone"] is True


@node
@pytest.mark.parametrize(
    "status",
    [
        {**FILED, "filing_state": "pending"},
        {**FILED, "filing_state": "standin"},
        {**FILED, "filing_state": "failed"},
        {**FILED, "filed_by": "none"},
        {"id": 7, "filed_by": "ai", "filing_state": "done"},
        {**FILED, "is_draft": True},
    ],
)
def test_nothing_is_said_for_a_note_still_waiting_failed_or_without_a_category(status):
    assert _run(status)["said"] == []


@node
@pytest.mark.parametrize("spec", [{"off": "remark"}, {"menu": True}, {"hidden": True}, {"noBuddy": True}, {"classes": ["nmb-sleep"]}, {"classes": ["nm-buddy-dragging"]}])
def test_the_figure_stays_quiet_when_switched_off_asleep_dragged_in_a_menu_or_hidden(spec):
    got = _run(FILED, **spec)
    assert got["out"] is False and got["said"] == []


def test_a_save_calls_it_from_both_places_the_filing_watch_settles():
    """Source text: the two call sites sit inside `saveEntry` and `watchFiling`, whose save path needs the whole app; the call itself runs in node above."""
    save = (ROOT / "frontend/js/capture-save.js").read_text(encoding="utf-8")
    assert save.count("nameMarkBuddyFiled(status, entry.id)") == 2
    assert 'else nameMarkBuddyFiled(saved, saved.id);' in save  # a note filed at once is said on the save
    assert "if (quiet) return;\n      nameMarkBuddyFiled(status, entry.id);" in save
    entries = (ROOT / "frontend/js/lazy-entries.js").read_text(encoding="utf-8")
    assert '"nameMarkBuddyRemark", "nameMarkBuddyFiled"' in entries
