"""Words typed in a document just before a reload survive it (INBOX 648;
found by the e2e flow pass, tests-e2e/specs/documents.spec.js).

A document saves itself 1.2 s after the typing stops. A Leave inside that
pause, a closed desktop window (which asks nothing), or a save the server
refused lost the newest words for good. Now the text is kept on this device
at that moment, the next save that lands drops it, and the next open of that
document offers it back once.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from tests._app_js import documents_text



def _function(source: str, head: str) -> str:
    start = source.index(head)
    end = source.index("\n}\n", start) + 3
    return source[start:end]


def test_kept_at_unload_and_on_a_refused_save_and_dropped_by_a_landed_one():
    source = documents_text()
    assert 'window.addEventListener("pagehide", keepDocEditLocally, true);' in source
    # The save body moved into docSaveOnce when saves were serialised.
    save = _function(source, "async function docSaveOnce(")
    landed = save[save.index("currentDoc = saved;") : save.index('$("doc-saved").textContent = "Saved";')]
    assert "forgetDocEditLocally(saved.id, saved.content)" in landed
    refused = save[save.index('$("doc-saved").textContent = "Not saved";') :]
    assert "keepDocEditLocally()" in refused[:200]
    assert "offerKeptDocEdit(doc);" in _function(source, "async function openDocument(id) {")


KEPT_PARTS = ("function dropKeptDocEdit(all, place) {", "function docKeptPlaces(all, id) {", "function offerKeptCopy(doc, kept, place) {")


def _run(kept: dict | None, doc: dict, *, dirty: bool = True, extra: str = "") -> dict:
    source = documents_text()
    parts = [
        _function(source, "function docKeptDrafts() {"),
        _function(source, "function docThisWindow() {"),
        _function(source, "function adoptKeptDocEdit(place) {"),
        _function(source, "function docStoreDrafts(all, kept) {"),
        _function(source, "function keepDocEditLocally() {"),
        _function(source, "function forgetDocEditLocally(id, landed) {"),
        _function(source, "function offerKeptDocEdit(doc) {"),
        *(_function(source, head) for head in KEPT_PARTS),
    ]
    script = (
        """
const DOC_EDIT_KEPT = "doc-edit-drafts";
const DOC_KEPT_MAX = 5;
const DOC_KEPT_DAYS = 14;
const store = {};
const prefs = {
  setJSON: (k, v) => { store[k] = JSON.stringify(v); },
  remove: (k) => { delete store[k]; },
  json: (k, fallback) => { try { const v = JSON.parse(store[k]); return v && typeof v === "object" ? v : fallback; } catch { return fallback; } },
};
const toasts = [];
function toastAction(message, label) { toasts.push([message, label]); }
function clipText(t) { return t; }
const title = { value: "Packing list", matches: () => false }; // also the lock overlay keepDocEditLocally reads (L-documents-125)
function $(id) { return title; }
function docText() { return "Passport. Charger."; }
function docEolApply(text) { return text; }
"""
        + f"let currentDoc = {json.dumps(doc)};\nlet docDirty = {json.dumps(dirty)};\n"
        # Kept copies are one per document, stamped now unless the test says.
        + (f"const k = {json.dumps(kept)}; store[DOC_EDIT_KEPT] = JSON.stringify({{[k.id]: {{at: Date.now(), ...k}}}});\n" if kept else "")
        + "\n".join(parts)
        + """
const before = DOC_EDIT_KEPT in store;
offerKeptDocEdit(currentDoc);
keepDocEditLocally();
"""
        + extra
        + """
const all = store[DOC_EDIT_KEPT] ? JSON.parse(store[DOC_EDIT_KEPT]) : {};
console.log(JSON.stringify({ before, toasts, all, kept: all[currentDoc.id] || Object.values(all)[0] || null }));
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


@needs_node
def test_a_kept_copy_that_differs_is_offered_back():
    doc = {"id": 7, "title": "Packing list", "content": "Passport."}
    got = _run({"id": 7, "title": "Packing list", "content": "Passport. Charger."}, doc, dirty=False)
    assert got["toasts"] == [["Your unsaved changes to “Packing list” were kept.", "Put them back"]]


@needs_node
def test_a_kept_copy_already_saved_is_dropped_without_a_word():
    doc = {"id": 7, "title": "Packing list", "content": "Passport. Charger."}
    got = _run({"id": 7, "title": "Packing list", "content": "Passport. Charger."}, doc, dirty=False)
    assert got["toasts"] == []
    assert got["kept"] is None


@needs_node
def test_another_documents_copy_is_left_for_that_document():
    doc = {"id": 8, "title": "Other", "content": "x"}
    got = _run({"id": 7, "title": "Packing list", "content": "kept"}, doc, dirty=False)
    assert got["toasts"] == []
    assert got["kept"]["id"] == 7


@needs_node
def test_unload_with_unsaved_words_keeps_them():
    got = _run(None, {"id": 7, "title": "Packing list", "content": "Passport."}, dirty=True)
    assert got["kept"]["id"] == 7
    assert got["kept"]["content"] == "Passport. Charger."


@needs_node
def test_a_second_documents_unsaved_words_do_not_replace_the_first():
    """Audit 1028 D5: one slot per document, not one for all."""
    got = _run({"id": 7, "title": "Packing list", "content": "kept"}, {"id": 8, "title": "Other", "content": "x"})
    assert set(got["all"]) == {"7", "8"}
    assert got["all"]["7"]["content"] == "kept"


@needs_node
def test_a_kept_copy_older_than_two_weeks_is_not_offered():
    """Audit 1028 D4: kept text does not sit on the device for ever."""
    old = {"id": 7, "title": "Packing list", "content": "old words", "at": 1}
    got = _run(old, {"id": 7, "title": "Packing list", "content": "Passport."}, dirty=False)
    assert got["toasts"] == []
    assert got["all"] == {}


@needs_node
def test_a_save_that_lands_keeps_the_words_another_window_could_not_save():
    """Window B's save is refused (changed elsewhere) and B is closed; window A's next save must not drop B's words."""
    doc = {"id": 7, "title": "Packing list", "content": "Passport."}
    theirs = {"id": 7, "title": "Packing list", "content": "from the other window", "by": "other"}
    got = _run(theirs, doc, dirty=False, extra='forgetDocEditLocally(7, "Passport. More.");')
    assert got["kept"]["content"] == "from the other window"
    # the same words landing, or this window's own copy, are dropped
    got = _run(theirs, doc, dirty=False, extra='forgetDocEditLocally(7, "from the other window");')
    assert got["kept"] is None
    got = _run(None, doc, extra='forgetDocEditLocally(7, "Passport. Charger. More.");')
    assert got["kept"] is None


@needs_node
def test_two_windows_unsaved_words_in_one_document_are_both_kept_and_both_offered():
    """L-general-10102: the second window to close wrote over the first one's words."""
    doc = {"id": 7, "title": "Packing list", "content": "Passport."}
    theirs = {"id": 7, "title": "Packing list", "content": "from the other window", "by": "other"}
    got = _run(theirs, doc, extra="toasts.length = 0; docDirty = false; offerKeptDocEdit(currentDoc);")
    assert sorted(one["content"] for one in got["all"].values()) == ["Passport. Charger.", "from the other window"]
    assert [t[0] for t in got["toasts"]] == [
        "Your unsaved changes to “Packing list” were kept.",
        "Your unsaved changes to “Packing list” in another window were kept.",
    ]
    # This window's save drops its own copy alone; the same words in both are one copy.
    got = _run(theirs, doc, extra='forgetDocEditLocally(7, "Passport. Charger.");')
    assert [one["content"] for one in got["all"].values()] == ["from the other window"]
    assert len(_run({**theirs, "content": "Passport. Charger."}, doc)["all"]) == 1
