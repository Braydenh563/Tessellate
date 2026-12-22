"""Source text: the bin's restore, its Undo and a drop's Undo are page code, so the functions run in node (L-general-4615, 4623, 4659)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

PAGE = """
const log = { sent: [], steps: [], toasts: [] };
let next = 90;
const refuse = JSON.parse(process.argv[1]);
const apiJson = async (path, o = {}) => {
  log.sent.push([o.method, path, ...(o.body ? [JSON.parse(o.body).token] : [])]);
  const why = refuse[path];
  if (why) throw Object.assign(new Error(why[1]), { status: why[0] });
  return o.method === "DELETE" ? { undo_token: `again-${(next += 1)}` } : { id: 7 };
};
const pushUndo = (label, undo, redo) => (log.steps.push(label), Object.assign(log, { undo, redo }));
const toast = (m, flag) => log.toasts.push([m, flag]);
const nounCount = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
const loadLibrary = async () => {}, loadEntries = loadLibrary, loadReminders = loadLibrary, renderLibraryImagesGallery = loadLibrary;
"""


def _between(name: str, start: str, end: str) -> str:
    text = (JS / name).read_text(encoding="utf-8")
    at = text.index(start)
    return text[at:text.index(end, at)]


def _run(body: str, refuse: dict | None = None) -> dict:
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    code = (
        PAGE
        + _between("undo-kit.js", "function pushUploadUndo", "\n}\n") + "\n}\n"
        + _between("library-render.js", "function binRoutes", "\n}\n") + "\n}\n"
        + _between("library-create-skills.js", "async function bringBack", "\n}\n") + "\n}\n"
        + f"(async () => {{ {body}; const {{ undo, redo, ...said }} = log; console.log(JSON.stringify(said)); }})();"
    )
    out = subprocess.run([node, "-e", code, json.dumps(refuse or {})], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


PICTURE = '{ kind: "archived", subtype: "picture", source: "media", id: "aa11", title: "fern.png" }'
FILE = '{ kind: "archived", subtype: "file", source: "attachment", id: "bb22", title: "plan.pdf" }'
NOTE = '{ kind: "archived", subtype: "note", id: 4, title: "The plan" }'


def test_a_deleted_picture_comes_back_by_its_token_and_undo_bins_the_same_one():
    got = _run(f"await bringBack([{PICTURE}]); await log.undo(); await log.redo()")
    assert got["sent"] == [
        ["POST", "/media/restore", "aa11"],
        ["DELETE", "/media/7"],
        ["POST", "/media/restore", "again-91"],
    ]
    assert got["steps"] == ["Restored “fern.png” from the bin"]


def test_a_note_is_put_back_before_its_file():
    got = _run(f"await bringBack([{FILE}, {NOTE}])")
    assert [path for _method, path, *_rest in got["sent"]] == ["/bin/note/4/restore", "/files/restore"]
    assert got["steps"] == ["Restored 2 items from the bin"]


def test_what_did_not_come_back_says_why_and_a_fault_is_red():
    waits = {"/files/restore": [409, "Its note is in the bin. Restore the note first."]}
    got = _run(f"log.n = await bringBack([{FILE}])", waits)
    assert got["n"] == 0 and got["steps"] == []
    assert got["toasts"] == [["Its note is in the bin. Restore the note first.", "info"]]
    got = _run(f"await bringBack([{FILE}])", {"/files/restore": [500, "no"]})
    assert got["toasts"] == [["1 item couldn't be restored.", True]]


def test_one_drop_is_one_undo_and_one_redo():
    got = _run('pushUploadUndo("Added 3 files", "/media", [{ id: 1 }, null, { id: 2 }]); await log.undo(); await log.redo()')
    assert got["steps"] == ["Added 3 files"]
    assert got["sent"] == [
        ["DELETE", "/media/1"], ["DELETE", "/media/2"],
        ["POST", "/media/restore", "again-91"], ["POST", "/media/restore", "again-92"],
    ]


def test_every_way_to_the_bin_opens_the_sub_tab_the_bin_is_on():
    text = (JS / "reveal-targets.js").read_text(encoding="utf-8")
    for name in ('"library-bin"', '"library-archived"', '"recycle-bin"'):
        block = text[text.index(f"{name}: {{"):]
        assert "flashLibraryItem.all();" in block[:block.index("libraryKind =")], name
