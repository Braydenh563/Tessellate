"""Source text: the outbox keeps blobs in IndexedDB from frontend JS; pytest has no browser or IndexedDB.

L-world-class-115: Capture holds staged pictures and files while the server is gone.

Before, a save with a staged picture or file while offline kept the words in
the box and said the server was not answering. Now the bytes go into IndexedDB
beside the outbox item (keyed by its client_key) and are sent on reconnect:
pictures upload first and their `staged:` urls are rewritten, the note is
posted, then the files attach to it. Driven with Playwright
`context.setOffline(true)` on :8870 (2026-11-14); the numbers are in the CHANGELOG line.
"""

import re
from pathlib import Path

import pytest

from tests._js_run import function, run

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _src(name):
    return (JS / name).read_text(encoding="utf-8")


_HELD = """
const said = [], status = { textContent: "", classList: { add: (name) => said.push("class " + name) } };
const fields = { "save-status": status, "entry-content": { value: "words" }, "entry-title": { value: "" }, "entry-tags": { value: "" } };
const $ = (id) => fields[id];
let captureStagedImages = ["picture"], captureStagedFiles = ["file"], stored = true;
const noteOutboxAdd = async (body, held) => (said.push(["held", body, held.images, held.files]), stored);
const clearStagedImages = () => said.push("images let go"), resetCaptureForm = () => said.push("form reset");
const renderCaptureFiles = () => said.push(["chips", captureStagedFiles]), focusCaptureBox = () => {};
"""


def _held_offline(body):
    source = "\n".join(function("capture-save.js", name) for name in ("heldOffline", "heldOffline.form", "heldOffline.left", "nextCapture"))
    source += "\n" + function("prefs.js", "heldUntil")
    return run(source, _HELD, body)


_SAVE = 'const sent = heldOffline.form(); const ok = await heldOffline(new TypeError("offline"), "body", null, null, sent);'


def test_the_staged_bytes_are_held_with_the_note_not_refused():
    """A save with staged pictures and files while the server is gone: the bytes go with the note, then are let go."""
    got = _held_offline(_SAVE + " return { ok, said, staged: captureStagedFiles };")
    assert got["ok"] is True and got["staged"] == []
    assert got["said"] == [["held", "body", ["picture"], ["file"]], "images let go", "form reset", ["chips", []]]


@pytest.mark.parametrize("status, waits", [(507, "there is room on this computer's disk"), (503, "the notebook can be written to again")])
def test_a_full_disk_or_a_busy_notebook_holds_the_note_and_names_what_it_waits_for(status, waits):
    """L-general-6552: such a note stayed in the form until Save was pressed again, though a board's change went in by itself."""
    fault = _SAVE.replace('new TypeError("offline")', f'Object.assign(new Error("no"), {{ status: {status} }})')
    assert _held_offline(fault + " return { ok, staged: captureStagedFiles };") == {"ok": True, "staged": []}
    told = _held_offline("stored = false; " + fault + " return status.textContent;")
    assert told == f"This could not be saved. Your note is kept here. Save again as soon as {waits}."


@pytest.mark.parametrize("status", [400, 401, 413, 422, 500])
def test_a_refusal_or_the_apps_own_error_is_never_held(status):
    fault = _SAVE.replace('new TypeError("offline")', f'Object.assign(new Error("no"), {{ status: {status} }})')
    assert _held_offline(fault + " return { ok, said, staged: captureStagedFiles };") == {"ok": False, "said": [], "staged": ["file"]}


def test_a_hold_that_fails_keeps_the_words_and_the_files_and_says_so():
    """No IndexedDB or no room: nothing is reset or let go."""
    got = _held_offline("stored = false; " + _SAVE + " return { ok, said, staged: captureStagedFiles, told: status.textContent };")
    assert got["ok"] is True and got["staged"] == ["file"] and got["said"][1:] == ["class error"]
    assert "Save again" in got["told"]


def test_the_outbox_stores_blobs_in_indexeddb_and_flushes_them_in_order():
    text = _src("quick-note.js")
    files = _src("quick-note-files.js")
    assert 'indexedDB.open("noteOutboxFiles", 1)' in files and "commitCaptureImages.send(" in files and '"/media/upload"' in _src("capture-upload.js")
    add = text[text.index("function noteOutboxAdd"):]
    add = add[: add.index("\n  }\n")]
    assert "held" in add and "quickNoteFiles.put(key, held)" in add
    flush = text[text.index("function flushNoteOutbox"):]
    flush = flush[: flush.index("function returnNoteToCapture")]
    # pictures first (rewriting the staged urls), then the note, then the bytes are dropped and the files attach from memory (a failure toasts per file, as online)
    order = [flush.index(s) for s in ("quickNoteFiles.upload(", "rewriteStagedUrls(", 'apiJson("/entries", { method: "POST"', "quickNoteFiles.drop(", "uploadStagedFiles(")]
    assert order == sorted(order)
    # a network failure mid-way keeps both the item and the bytes for the next try
    assert re.search(r"if \(api\.later\(error\)\) \{\s+waitsFor = heldUntil\(error\) \|\| waitsFor;\s+break;", flush)
    # the pending row names the held pictures and files instead of a broken staged url
    assert "stripStagedUrls(body)" in text and "Files kept with it" in text


def test_the_item_sent_never_carries_the_blob_marker():
    flush = _src("quick-note.js")
    flush = flush[flush.index("function flushNoteOutbox"):]
    assert re.search(r"queued_at: _queuedAt, [^}]*blobs: hasFiles, [^}]*\.\.\.payload", flush)


def test_every_save_of_typed_words_is_on_the_page_before_the_server_can_go():
    """Source text: the save scripts load late, and one first asked for offline cannot be fetched: Capture's Save did
    nothing and kept nothing (L-ui-modernisation-3062, driven with the network off)."""
    app = _src("app.js")
    warmed = re.search(r'setTimeout\(\(\) => \[([^\]]*)\]\.forEach\(ensureModule\)', app)
    assert warmed and {"quickNote", "captureSave", "writingDesk", "reminders"} <= set(re.findall(r'"(\w+)"', warmed[1]))


def test_a_held_save_is_said_once_by_the_notice_that_can_retry():
    """L-general-4800: the line under the box repeated the notice above it, so
    one failed save read as two."""
    text = _src("capture-save.js")
    block = text[text.index("async function heldOffline"):]
    block = block[: block.index("\n//: What the form holds")]
    assert "Saved on this device" not in block
    notes = (JS.parent / "surfaces" / "notes.html").read_text(encoding="utf-8")
    assert 'id="note-outbox-retry">Try again</button>' in notes
