"""Source text: the unlock bundle runs in the browser, so this loads the real vault-unlock.js under node with fakes and reads what it seals.

A lock seals the unsaved document copies and the undo store (L-documents-125).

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

from tests._js_run import function, run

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
  json: (k, f = null) => (store.has(k) ? JSON.parse(store.get(k)) : f),
};
const window = globalThis;
const document = { getElementById: () => null, dispatchEvent: () => {}, addEventListener: () => {} };
const spacesCache = [], activeSpaceId = () => "default";
let sealed = null, cleared = 0, kept = 0;
const CAP = %d;
function undoStoreClear() { cleared += 1; }
window.keepDocEditLocally = () => { kept += 1; };
const toasts = [];
function toast(text) { toasts.push(text); }
async function apiJson(url, opts = {}) {
  if (opts.method === "PUT") {
    const fields = JSON.parse(opts.body).fields;
    if (Object.values(fields).reduce((n, v) => n + v.length, 0) > CAP) throw Object.assign(new Error("Too much typed text to keep."), { status: 413 });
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
        + "\nconsole.log(JSON.stringify({ store: Object.fromEntries(store), sealed, cleared, kept, toasts }));\n})();\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


@needs_node
def test_a_lock_takes_the_document_copy_off_the_device_and_unlock_brings_it_back():
    """A lock takes the document copy off the device and unlock brings it back: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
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
    """Over the seal's cap: the note draft is still sealed; a copy of a document that is not private stays as before."""
    big = json.dumps({"7": {"id": 7, "title": "T", "content": "x" * 50, "at": 1, "private": False}})
    got = _run(
        f"""
prefs.set("note-edit-draft", "half a note");
prefs.set("doc-edit-drafts", {json.dumps(big)});
await typedWords("keep");
""",
        cap=60,
    )
    assert got["sealed"] == {"@note-edit-draft": "half a note"}
    assert got["store"] == {"doc-edit-drafts": big}


@needs_node
def test_a_private_copy_too_big_to_seal_never_stays_readable():
    """L-documents-179: over the cap, the copy of a private document (or one whose privacy is not
    known) stayed in localStorage in plain text after Lock. It is discarded, the copies of documents
    that are not private stay, and the unlock says some changes were discarded."""
    drafts = {
        "7": {"id": 7, "title": "T", "content": PROBE + "x" * 50, "at": 1, "private": True},
        "new": {"id": "new", "title": "N", "content": PROBE, "at": 2},
        "8": {"id": 8, "title": "P", "content": "open words", "at": 3, "private": False},
    }
    got = _run(
        f"""
prefs.set("note-edit-draft", "half a note");
prefs.set("doc-edit-drafts", {json.dumps(json.dumps(drafts))});
await typedWords("keep");
const afterLock = JSON.stringify(Object.fromEntries(store));
if (afterLock.includes("{PROBE}")) throw new Error("private draft readable after lock: " + afterLock);
await typedWords("restore");
""",
        cap=60,
    )
    assert json.loads(got["store"]["doc-edit-drafts"]) == {"8": drafts["8"]}
    assert got["store"]["note-edit-draft"] == "half a note"
    assert "doc-drafts-discarded" not in got["store"]
    assert got["toasts"] == ["Some unsaved document changes were too large to keep through the lock and were discarded."]


@needs_node
def test_a_failed_seal_that_is_not_over_the_cap_keeps_every_copy():
    """A refusal that is not the size cap (sign-in off, offline) loses nothing: the copies stay."""
    drafts = json.dumps({"7": {"id": 7, "title": "T", "content": "words", "at": 1, "private": True}})
    got = _run(
        f"""
apiJson = async () => {{ throw Object.assign(new Error("Unlock first."), {{ status: 409 }}); }};
prefs.set("doc-edit-drafts", {json.dumps(drafts)});
await typedWords("keep");
"""
    )
    assert got["store"] == {"doc-edit-drafts": drafts}


def test_every_kept_text_key_is_on_the_lock_list():
    """A new localStorage key holding typed text must join `KEPT_TEXT_KEYS`, or a lock leaves it readable."""
    unlock = (ROOT / "vault-unlock.js").read_text(encoding="utf-8")
    listed = re.search(r"const KEPT_TEXT_KEYS = \[(.*?)\];", unlock).group(1)
    for key in ("EDIT_DRAFT", '"doc-edit-drafts"', '"quickNoteDraft"', '"captureCardDraft"', '"diagram-drafts"'):
        assert key in listed
    surface = (ROOT / "documents-kept.js").read_text(encoding="utf-8")
    assert 'const DOC_EDIT_KEPT = "doc-edit-drafts";' in surface
    for name, line in (
        ("quick-note.js", 'const QUICK_NOTE_DRAFT_KEY = "quickNoteDraft";'),
        ("capture-card.js", 'const CAPTURE_DRAFT_KEY = "captureCardDraft";'),
        ("diagram-embed.js", 'const DRAFTS = "diagram-drafts";'),
    ):
        assert line in (ROOT / name).read_text(encoding="utf-8")
    #: The reload after a lock fires `pagehide`: a dialog must not write back what was just sealed.
    diagram = (ROOT / "diagram-embed.js").read_text(encoding="utf-8")
    assert "if (closing || !draftId || lockedByHand) return;" in diagram


def test_the_lock_lets_the_open_document_go():
    """Measured before the fix: lock mid-edit, unlock, reopen, and the document was saved as ""
    (the emptied editor stayed dirty on the same document). The lock drops the pending save and the document."""
    cm = (ROOT / "documents-cm-load.js").read_text(encoding="utf-8")
    watch = cm[cm.index("function docWatchLock()"):]
    watch = watch[: watch.index("docResetDocument(\"\")")]
    assert watch.index("docLockPurged(true);") < watch.index("if (!docCmView) return;")
    purged = cm[cm.index("function docLockPurged(locked)"):]
    purged = purged[: purged.index("\n  }\n")]
    for line in ("clearTimeout(docSaveTimer);", "docDirty = false;", "currentDoc = null;"):
        assert purged.index("if (!locked) return;") < purged.index(line)
    surface = (ROOT / "documents-kept.js").read_text(encoding="utf-8")
    keep = surface[surface.index("function keepDocEditLocally()"):]
    assert keep.index('[data-mode="prompt"])\')) return;') < keep.index("docText()")


def _run_save(steps: str) -> dict:
    """documents-save.js under node with the editor's globals stubbed: what a save sends."""
    source = (ROOT / "documents-save.js").read_text(encoding="utf-8")
    script = (
        """
const window = globalThis;
// documents-save.js listens for visibility and focus at load (L-documents-164): the page's two emitters, stubbed.
const document = { addEventListener() {}, dispatchEvent() {}, hidden: false };
window.addEventListener = () => {};
const el = () => ({ value: "", textContent: "", classList: { add() {}, remove() {}, contains() { return false; } }, addEventListener() {}, append() {} });
const els = {};
const $ = (id) => (els[id] ||= el());
let currentDoc = { id: 7, title: "Plan", content: "Plan text", content_hash: "h", file_type: "md" };
let docDirty = false, docConflictPending = null, docs = [], editorText = "";
const sent = [], toasts = [], kept = [];
const docText = () => editorText;
const scheduleDocFacts = () => {}, scheduleDocPreview = () => {}, docSetStatusText = () => {}, renderDocList = () => {};
const keepDocEditLocally = () => kept.push(editorText), forgetDocEditLocally = () => {};
const ensureDocumentExists = async () => { sent.push("create"); };
const toast = (text) => toasts.push(text), voiceLine = (_k, _w, why) => why, isEditConflict = () => false;
const renderDocComments = { threads: () => [] }, docRunAfterSave = () => {}, docNextName = () => "Untitled", docsMadeThisSession = new Set();
const docMaxChars = () => 1e9, docStampSaved = () => {}, docFillBlankTitle = () => false, docRetrySave = () => {}, privateSpaces = () => {}, docEolApply = (text) => text, docEolName = () => ""; // globals documents-save.js reads since L-documents-164, 185, 272, 291, 2125
let serverUnreachable = false, docSaveFailedSaid = false;
async function apiJson(url, opts) { sent.push(JSON.parse(opts.body).content); throw new Error("Locked"); }
"""
        + source
        + "\n(async () => {\n"
        + steps
        + "\nconsole.log(JSON.stringify({ sent, toasts, kept }));\n})();\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


@needs_node
def test_a_purged_editor_is_never_saved():
    """L-documents-146: the autosave pending at a lock fired after the purge and sent the emptied
    editor; after unlock, leaving the document wrote "" over it (PUT 200). Purged, nothing is sent."""
    got = _run_save(
        """
docSaveQueue.purged = true;
await saveDocument({ silent: true });
markDocDirty();
"""
    )
    assert got == {"sent": [], "toasts": [], "kept": []}


@needs_node
def test_a_save_in_flight_at_the_lock_says_nothing_false():
    """It carried the real words (sent before the purge); its 401 says nothing behind the lock
    and keeps no copy of the emptied editor: the sealed copy holds the words."""
    got = _run_save(
        """
editorText = "Plan text typed";
const flight = saveDocument({ silent: true });
docSaveQueue.purged = true;
editorText = "";
await flight;
"""
    )
    assert got == {"sent": ["Plan text typed"], "toasts": [], "kept": []}


@needs_node
def test_the_lock_marks_the_editor_purged_and_unlock_reopens_the_document():
    """The purge sets the flag and remembers the open document; the unlock's restore (after the
    sealed copies are back) reopens it from the server, only while its address still shows."""
    wiring = 'document.addEventListener("typed-words-back", docReopenAfterLock);'
    watched = "\n".join(function("documents-cm-load.js", name) for name in ("docWatchLock", "docLockPurged", "docReopenAfterLock"))
    #: The file's own line that hangs the reopen on the event: without it, the event below finds no listener.
    watched += "\n" + "\n".join(line for line in (ROOT / "documents-cm-load.js").read_text(encoding="utf-8").split("\n") if line.strip() == wiring)
    seen = run(watched, """
    let hidden = true, changed, docDirty = true, docSaveTimer = 0, currentDoc = { id: 7 };
    const on = {}, opened = [], overlay = { dataset: {}, classList: { contains: () => hidden } };
    const document = { getElementById: () => overlay, addEventListener: (type, fn) => { on[type] = fn; } };
    class MutationObserver { constructor(fn) { changed = fn; } observe() {} disconnect() {} }
    const window = globalThis, location = { hash: "#/docs/7" }, docCmView = null, docSaveQueue = (window.docSaveQueue = { purged: false });
    const loadDocuments = (id) => opened.push(id);
    """, """
    const turn = (locked) => { hidden = !locked; changed(); };
    docWatchLock();
    turn(true);
    const at = [docSaveQueue.purged, currentDoc, docDirty];
    turn(false);
    const after = docSaveQueue.purged;
    on["typed-words-back"]?.();
    currentDoc = { id: 7 };
    turn(true);
    turn(false);
    location.hash = "#/notes";
    on["typed-words-back"]?.();
    return [at, after, opened];
    """)
    assert seen == [[True, None, False], False, [7]]

    #: The unlock says "typed-words-back" only once the kept copy is back in its store, so the reopen can offer it.
    draft = json.dumps({"7": {"id": 7, "title": "T", "content": PROBE, "at": 1}})
    got = _run(
        f"""
let there = "no event";
document.dispatchEvent = (event) => {{ if (event.type === "typed-words-back") there = prefs.get("doc-edit-drafts", "not yet back"); }};
prefs.set("doc-edit-drafts", {json.dumps(draft)});
await typedWords("keep");
await typedWords("restore");
prefs.set("seen-at-the-event", there);
"""
    )
    assert PROBE in got["store"]["seen-at-the-event"]

def test_the_kept_copy_records_whether_its_document_is_private():
    """The lock's discard (L-documents-179) reads this flag; without it every copy counts as private."""
    surface = (ROOT / "documents-kept.js").read_text(encoding="utf-8")
    keep = surface[surface.index("function keepDocEditLocally()"):]
    keep = keep[: keep.index("\n  }\n")]
    assert "private: Boolean(currentDoc.is_private)" in keep


@needs_node
@pytest.mark.parametrize("already", ["", "newer words"])
def test_the_desks_source_is_known_before_any_box_is_refilled(already):
    """A private note's words come back to the desk: its source is set before the first `input` event, whose
    listener would otherwise store the words in the browser."""
    got = _run(
        f"""
globalThis.draftFromNote = null; globalThis.draftNoteId = null; globalThis.draftNoteLabel = "";
globalThis.renderDraftTarget = () => {{}};
globalThis.saveDraftLocally = () => {{ if (!draftFromNote) prefs.set("writingRoomDraft", boxes["draft-text"].value); else prefs.remove("writingRoomDraft"); }};
globalThis.Event = class {{}};
const boxes = {{}};
for (const id of ["draft-text", "draft-thoughts"]) boxes[id] = {{ id, value: "", dispatchEvent: () => saveDraftLocally() }};
boxes["draft-thoughts"].value = {json.dumps(already)};
document.getElementById = globalThis.$ = (id) => boxes[id] || null;
sealed = {{ "draft-text": "{PROBE}", "@desk-from": JSON.stringify({{ from: 7, note: 7, label: "A private note" }}) }};
await typedWords("restore");
if (draftFromNote !== 7) throw new Error("source lost: " + draftFromNote);
if (boxes["draft-text"].value !== "{PROBE}") throw new Error("words not given back");
"""
    )
    assert PROBE not in json.dumps(got["store"])
