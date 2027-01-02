"""An edit left in the note form survives a reload (INBOX 648; found by the
e2e flow pass, tests-e2e/specs/notes.spec.js).

The Capture box kept its draft on this device and the note edit form did
not: the browser asked before a reload, and a Leave, or the desktop window
closing (which asks nothing), lost the edit for good. Now each change is kept
in localStorage until Save or Cancel, and the next start offers it back once.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import frontend_text

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
PANELS = JS / "note-edit-kept.js"


def _function(source: str, head: str) -> str:
    start = source.index(head)
    end = source.index("\n}\n", start) + 3
    return source[start:end]


def test_every_change_is_kept_and_save_or_cancel_forgets_it():
    source = frontend_text("note-edit-panels.js")
    keep = source[source.index("const keepDraft = () => {") :]
    keep = keep[: keep.index("\n  };")]
    assert "keepNoteEditLocally(noteFormDraft)" in keep
    save = source[source.index('toast("Note saved.");') - 300 : source.index('toast("Note saved.");')]
    #: Save closes through the one way out (`renderEditForm.saved`, `closeNoteForm`), which forgets it.
    assert "renderEditForm.saved(entry.id, answer)" in save
    assert "return closeNoteForm();" in _function(source, "renderEditForm.saved = (id, answer) => {")
    assert "forgetNoteEditLocally()" in _function(source, "function closeNoteForm() {")
    # Opening another note's form drops the other note's kept edit.
    opener = _function(frontend_text("notes-lazy.js"), "async function openNoteEditor(")
    assert "forgetNoteEditLocally" in opener
    # And the offer runs when the file arrives.
    assert "\nofferKeptNoteEdit();" in source


def _offer(kept: dict | None, note_content: str, api_error: str | None = None) -> dict:
    source = frontend_text("note-edit-panels.js")
    parts = [
        _function(source, "function keepNoteEditLocally(draft, now = false) {"),
        _function(source, "function forgetNoteEditLocally() {"),
        re.search(r"(?m)^ *const keptName = .+$", source).group(0),
        re.search(r"(?m)^ *const keptLabel = .+$", source).group(0),
        _function(source, "async function offerKeptNoteEdit() {"),
    ]
    script = (
        """
const NOTE_EDIT_KEPT = "note-edit-draft";
const store = {};
const prefs = {
  setJSON: (k, v) => { store[k] = JSON.stringify(v); },
  set: (k, v) => { store[k] = String(v); return true; },
  remove: (k) => { delete store[k]; },
  json: (k, fallback) => { try { const v = JSON.parse(store[k]); return v && typeof v === "object" ? v : fallback; } catch { return fallback; } },
};
let editingId = null; const appState = { get: () => editingId }; const setEditingNote = (id) => { editingId = id; };
const toasts = [];
function toastAction(message, label) { toasts.push([message, label]); }
const keptEdit = { awaitsUnlock: false, timer: 0 };
async function apiJson() {
  if (API_ERROR) throw Object.assign(new Error("x"), JSON.parse(API_ERROR));
  return { id: 4, content: NOTE_CONTENT };
}
function withTitle(content, title) { return title ? `# ${title}\\n\\n${content}` : content; }
function clipText(t) { return t; }
function noteNamePlain(t) { return t; }
function notePreviewText(t) { return t; }
"""
        + f"const NOTE_CONTENT = {json.dumps(note_content)};\n"
        + f"const API_ERROR = {json.dumps(api_error)};\n"
        + (f"store[NOTE_EDIT_KEPT] = {json.dumps(json.dumps(kept))};\n" if kept else "")
        + "\n".join(parts)
        + """
offerKeptNoteEdit().then(() => console.log(JSON.stringify({ toasts, kept: NOTE_EDIT_KEPT in store, waiting: keptEdit.awaitsUnlock })));
"""
    )
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_kept_edit_is_offered_back():
    out = _offer({"id": 4, "title": "Bike", "content": "the lock code is 2210"}, "# Bike\n\nthe lock code is 2201")
    assert out["toasts"] == [["Your unsaved changes to “Bike” were kept.", "Open them"]], out
    assert out["kept"] is True


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_kept_edit_already_saved_is_dropped_quietly():
    out = _offer({"id": 4, "title": "Bike", "content": "the lock code is 2210"}, "# Bike\n\nthe lock code is 2210")
    assert out == {"toasts": [], "kept": False, "waiting": False}, out


KEPT = {"id": 4, "title": "Bike", "content": "the lock code is 2210"}


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_locked_server_keeps_the_edit_and_waits_for_the_unlock():
    # A restarted server answers 401 until sign-in; reading that as "the note
    # is gone" threw the kept edit away (tests-e2e/specs/draft-recovery.spec.js).
    out = _offer(KEPT, "x", api_error=json.dumps({"isLockout": True}))
    assert out == {"toasts": [], "kept": True, "waiting": True}, out


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_unreachable_server_keeps_the_edit_too():
    out = _offer(KEPT, "x", api_error=json.dumps({}))
    assert out == {"toasts": [], "kept": True, "waiting": False}, out


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_note_that_is_gone_still_offers_its_words():
    # Purged for good, the typed words are the only copy: they were dropped, and are now offered as a new note.
    out = _offer({"id": 4, "title": "Bike", "content": "the lock code is 2210"}, "x", api_error=json.dumps({"status": 404}))
    assert out == {"toasts": [["Your unsaved changes to “Bike” were kept.", "Save as a new note"]], "kept": True, "waiting": False}, out


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_note_that_is_gone_with_no_words_kept_lets_the_edit_go():
    out = _offer({"id": 4, "title": "", "content": ""}, "x", api_error=json.dumps({"status": 404}))
    assert out == {"toasts": [], "kept": False, "waiting": False}, out


def test_opening_the_note_restores_its_kept_edit_instead_of_wiping_it():
    """L-general-461: the offer toast lasts seconds; Edit afterwards wiped the kept copy."""
    opener = _function(frontend_text("notes-lazy.js"), "async function openNoteEditor(")
    # Only a form that was open (and confirmed away) drops the kept copy.
    assert "formWasOpen && typeof forgetNoteEditLocally" in opener
    form = frontend_text("note-edit-panels.js")
    form = form[form.index("function restoreKeptNoteEdit(entry, discard) {") :]
    form = form[: form.index("\n}\n")]
    assert "prefs.json(NOTE_EDIT_KEPT" in form
    assert "kept.id !== entry.id" in form
    assert "noteFormDraft = { id: kept.id" in form
    assert "Discard them" in form


def _send(kept: dict, answer: str = "", on_screen: int | None = None, undo: bool = False, opening: int | None = None) -> dict:
    source = frontend_text("note-edit-panels.js")
    parts = [_function(source, head) for head in ("async function sendKeptDocuments() {", "async function sendKeptDocument(kept) {")]
    script = (
        f"const store = {json.dumps({str(one['id']): one for one in [kept]})}, ANSWER = {json.dumps(answer)}, UNDO = {json.dumps(undo)};\n"
        f"let currentDoc = {json.dumps({'id': on_screen} if on_screen else None)};\n"
        f"const OPENING = {json.dumps({'id': opening} if opening else None)};\n"
        "if (OPENING) globalThis.routerRestore = { done: new Promise((r) => setTimeout(() => { currentDoc = OPENING; r(); }, 20)) };\n"
        f"const SPACE_ALL = 'all', said = [], sent = [];\n"
        """
const prefs = { json: () => store, setJSON: () => {}, remove: () => {} };
const toast = (text) => said.push(text), toastAction = (text, label) => said.push(text + " " + label), clipText = (t) => t;
const apiJson = async (route, init) => {
  if (!init.body) return { title: "Was", content: "before" };
  sent.push([route, JSON.parse(init.body)]);
  if (ANSWER) throw Object.assign(new Error("x"), JSON.parse(ANSWER));
  return { content_hash: `h${sent.length}` };
};
let step = null;
const offerUndo = (label, text, undo, redo) => { said.push(text); step = [undo, redo]; };
"""
        + "\n".join(parts)
        + "\nsendKeptDocuments().then(async () => { if (UNDO) for (const run of step) await run(); }).then(() => console.log(JSON.stringify({ said, sent, kept: Object.keys(store) })));"
    )
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


KEPT = {"id": 7, "title": "Plan", "content": "one\ntwo", "base": "abc", "at": 5, "private": False, "eol": "\r\n"}


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_documents_kept_words_go_in_when_the_server_is_back():
    """Typed while the server was away, they waited unsaid until that document was opened, then were dropped after two weeks."""
    out = _send(KEPT)
    assert out["sent"] == [["/documents/7", {"title": "Plan", "content": "one\r\ntwo", "base_hash": "abc"}]]
    assert out["said"] == ["Your unsaved changes to “Plan” are in your notebook now."] and out["kept"] == []


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_kept_words_that_went_in_can_be_taken_back_and_put_in_again():
    sent = [body for _, body in _send(KEPT, undo=True)["sent"]]
    assert sent[1:] == [{"title": "Was", "content": "before", "base_hash": "h1"}, {"title": "Plan", "content": "one\r\ntwo", "base_hash": "h2"}]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("answer, said", [
    ('{"status": 409}', ["Your unsaved changes to “Plan” were kept. Open them"]),
    ('{"status": 401, "isLockout": true}', []),
    ("{}", []),
])
def test_a_documents_kept_words_stay_when_they_cannot_go_in(answer, said):
    out = _send(KEPT, answer)
    assert out["said"] == said and out["kept"] == ["7"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_document_on_screen_saves_itself():
    assert _send(KEPT, on_screen=7)["sent"] == []


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_document_the_page_was_opened_on_puts_its_own_back():
    # CI, 2026-12-25: on a slow start the words were sent under the document while it opened, which then had none to
    # put back and no Undo to offer.
    assert _send(KEPT, opening=7)["sent"] == []
    assert len(_send(KEPT, opening=8)["sent"]) == 1


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_refused_save_says_why_and_keeps_the_form():
    """A note binned (or a server error) under an open form: Save changes did nothing and said nothing."""
    source = frontend_text("note-edit-panels.js")
    start = source.index("renderEditForm.once = (run) => {")
    once = source[start : source.index("\n};\n", start) + 4]
    script = (
        "const said = []; const renderEditForm = {};\n"
        "const toast = (m, err) => said.push([m, err]); const voiceLine = () => 'fallback';\n"
        + once
        + """
let ran = 0;
const save = renderEditForm.once(async () => { ran++; throw new Error("This note is in the bin. Restore it first."); });
save().then(() => save()).then(() => console.log(JSON.stringify({ ran, said })));
"""
    )
    done = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert done["ran"] == 2, "a refused save must leave the button usable"
    assert done["said"][0] == ["This note is in the bin. Restore it first.", True]
