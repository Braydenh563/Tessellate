"""A lock seals the unsaved document copies and the undo store (L-documents-125).

The audit of 2026-12-06 found `doc-edit-drafts` (documents-surface.js) still in
localStorage, in plain text, after Lock: note drafts were sealed, document
drafts were not. This runs the real vault-unlock.js under node with a fake
`prefs` and a fake `/kept-words`, locks, and reads what is left.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "frontend" / "js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

PROBE = "SECRETWORDS-IN-DRAFT"


def _run(steps: str, cap: int = 400_000) -> dict:
    source = (ROOT / "vault-unlock.js").read_text(encoding="utf-8")
    script = (
        """
const store = new Map();
const prefs = {
  get: (k, f = "") => (store.has(k) ? store.get(k) : f),
  has: (k) => store.has(k),
  set: (k, v) => store.set(k, String(v)),
  remove: (k) => store.delete(k),
};
const window = globalThis;
const document = { getElementById: () => null };
let sealed = null, cleared = 0, kept = 0;
const CAP = %d;
function undoStoreClear() { cleared += 1; }
window.keepDocEditLocally = () => { kept += 1; };
function toast() {}
async function apiJson(url, opts = {}) {
  if (opts.method === "PUT") {
    const fields = JSON.parse(opts.body).fields;
    if (Object.values(fields).reduce((n, v) => n + v.length, 0) > CAP) throw new Error("413");
    sealed = fields;
    return {};
  }
  return { fields: sealed || {} };
}
async function api() { sealed = null; }
"""
        % cap
        + source
        + "\n(async () => {\n"
        + steps
        + "\nconsole.log(JSON.stringify({ store: Object.fromEntries(store), sealed, cleared, kept }));\n})();\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


@needs_node
def test_a_lock_takes_the_document_copy_off_the_device_and_unlock_brings_it_back():
    draft = json.dumps({"7": {"id": 7, "title": "T", "content": PROBE, "at": 1}})
    got = _run(
        f"""
prefs.set("doc-edit-drafts", {json.dumps(draft)});
await typedWords("keep");
const afterLock = JSON.stringify(Object.fromEntries(store));
if (afterLock.includes("{PROBE}")) throw new Error("draft readable after lock: " + afterLock);
await typedWords("restore");
"""
    )
    assert PROBE in got["store"]["doc-edit-drafts"]
    assert got["cleared"] == 1 and got["kept"] == 1
    assert got["sealed"] is None  # the seal is dropped once handed back


@needs_node
def test_a_copy_too_big_to_seal_stays_and_the_boxes_are_still_sealed():
    """Over the seal's cap: the note draft is still sealed; the document copy stays as before."""
    big = "x" * 50
    got = _run(
        f"""
prefs.set("note-edit-draft", "half a note");
prefs.set("doc-edit-drafts", "{big}");
await typedWords("keep");
""",
        cap=20,
    )
    assert got["sealed"] == {"@note-edit-draft": "half a note"}
    assert got["store"] == {"doc-edit-drafts": big}


def test_every_kept_text_key_is_on_the_lock_list():
    """A new localStorage key holding typed text must join `KEPT_TEXT_KEYS`, or a lock leaves it readable."""
    unlock = (ROOT / "vault-unlock.js").read_text(encoding="utf-8")
    listed = re.search(r"const KEPT_TEXT_KEYS = \[(.*?)\];", unlock).group(1)
    for key in ("EDIT_DRAFT", '"doc-edit-drafts"'):
        assert key in listed
    surface = (ROOT / "documents-surface.js").read_text(encoding="utf-8")
    assert 'const DOC_EDIT_KEPT = "doc-edit-drafts";' in surface


def test_the_lock_lets_the_open_document_go():
    """Measured before the fix: lock mid-edit, unlock, reopen, and the document was saved as ""
    (the emptied editor stayed dirty on the same document). The lock drops the pending save and the document."""
    cm = (ROOT / "documents-cm-load.js").read_text(encoding="utf-8")
    watch = cm[cm.index("function docWatchLock()"):]
    watch = watch[: watch.index("docResetDocument(\"\")")]
    for line in ("clearTimeout(docSaveTimer);", "docDirty = false;", "currentDoc = null;"):
        assert watch.index(line) < watch.index("if (!docCmView) return;")
    surface = (ROOT / "documents-surface.js").read_text(encoding="utf-8")
    keep = surface[surface.index("function keepDocEditLocally()"):]
    assert keep.index('[data-mode="prompt"])\')) return;') < keep.index("docText()")
