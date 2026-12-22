"""Words typed at an awkward moment stay in the document they were typed in (bug hunt, 2026-12-22).

Each scenario was reproduced in the running app first, with the server slowed or the document taken away
from under the editor, and is run here against the app's own functions in node:

* typed while another document was on its way (a GET of 1.5 s): the words were dropped;
* typed on a blank page whose document was still being made (a slow POST), then another document opened: the
  other document's text was saved as a second document and the typed words were lost;
* the open document deleted or archived after being opened by a click: it stayed on screen with nothing
  behind it, and the next key made a duplicate of it;
* the open document binned from the Library: every word typed into it was refused.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import documents_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

OWN = (
    "currentDoc docDirty docs apiJson apiPagedList docOpenSeq docLoadSeen docSaveQueue docEditSeq docSaveTimer docConflictPending "
    "docText saveDocument ensureDocumentExists forgetDocEditLocally docResetDocument docRememberPositionNow docDropIfUntouched "
    "ensureModule ensureDocEditor loadDocuments tabFirstRead pushUndo toastUndo undoAction toast confirmDialog showNoDocument $ "
    "screen server log stub wait type"
).split()


def _function(source: str, head: str) -> str:
    start = source.index(head)
    return source[start : source.index("\n}\n", start) + 3]


def _run(scenario: str) -> dict:
    source = documents_text()
    declarations = "\n".join(
        line for line in source.splitlines() if line.startswith(("let docOpenSeq", "const docLoadSeen", "const docSaveQueue"))
    )
    heads = [
        "function markDocDirty() {",
        "async function openDocument(id) {",
        "async function startBlankDocument(fileType = null) {",
        "async function loadDocumentsNow(selectId) {",
        "async function deleteDocumentWithUndo(doc) {",
        "async function archiveDocumentWithUndo(doc",
    ]
    #: The doors the fix added; absent in an older tree, where the scenarios fail on their own terms.
    heads += [head for head in ("function docLetGo(id) {", "async function docFlushBeforeLeaving(id) {", "async function docLeaveIfGone() {") if head in source]
    lifted = "\n".join(
        _function(source, head).replace("async function ", "function ", 1).replace("function ", ("globalThis.%s = async function " if head.startswith("async") else "globalThis.%s = function ") % head.split("function ")[1].split("(")[0], 1)
        for head in heads
    )
    script = (
        """
let currentDoc = null, docDirty = false, docs = [], docEditSeq = 0, docSaveTimer = null, docConflictPending = null;
const stub = new Proxy(function () {}, { get: (t, k) => (k === "then" ? undefined : k === Symbol.toPrimitive ? () => "" : stub), apply: () => stub, set: () => true });
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const screen = { text: "" };
const server = { rows: new Map([[1, "one"], [2, "two"], [3, "three"]]), gone: new Set(), slow: {}, made: 0 };
const log = [];
const $ = () => stub;
async function apiJson(path, { method = "GET" } = {}) {
  const [, , id, act] = path.split("/");
  const n = Number(id);
  log.push(`${method} ${path}`);
  await wait(server.slow[`${method} ${n}`] || 1);
  if (method === "DELETE" || act === "archive") return server.gone.add(n), {};
  if (act === "restore" || act === "unarchive") return server.gone.delete(n), {};
  if (server.gone.has(n)) throw Object.assign(new Error("gone"), { status: 404 });
  return { id: n, title: "d" + n, content: server.rows.get(n) };
}
const apiPagedList = async () => (await wait(2), [...server.rows.keys()].filter((id) => !server.gone.has(id)).map((id) => ({ id })));
const tabFirstRead = { take: () => null };
const docText = () => screen.text;
const docResetDocument = (text) => { screen.text = text; };
async function saveDocument() {
  if (!currentDoc) return;
  const id = currentDoc.id, text = screen.text;
  docDirty = false;
  await wait(3);
  server.rows.set(id, text);
}
async function ensureDocumentExists() {
  const text = screen.text;
  await wait(server.slow.create || 1);
  const id = 100 + ++server.made;
  server.rows.set(id, text);
  currentDoc = { id, title: "", content: text };
  return currentDoc;
}
const forgetDocEditLocally = () => {}, docRememberPositionNow = () => {}, docDropIfUntouched = async () => {}, ensureModule = async () => {}, ensureDocEditor = async () => {};
const showNoDocument = () => { currentDoc = null; screen.text = ""; };
const loadDocuments = (id) => globalThis.loadDocumentsNow(id);
const pushUndo = (label, undo, redo) => ({ label, undo, redo });
const toastUndo = () => {}, undoAction = async () => {}, toast = () => {}, confirmDialog = async () => true;
//: What a key does: the surface holds the word, then the editor says it changed.
const type = (word) => { screen.text += word; globalThis.markDocDirty(); };
"""
        + declarations
        + f"\nconst own = {json.dumps(OWN)};\n"
        + "const scope = new Proxy({}, { has: (t, k) => !(k in globalThis) && !own.includes(k), get: (t, k) => (k === Symbol.unscopables ? undefined : stub) });\n"
        + "with (scope) {\n"
        + lifted
        + "\n}\n(async () => {\n"
        + scenario
        + "\nif (docDirty) await saveDocument();\n"
        + "console.log(JSON.stringify({ open: currentDoc && currentDoc.id, screen: screen.text, rows: Object.fromEntries(server.rows), log }));\nprocess.exit(0);\n})();\n"
    )
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_words_typed_while_another_document_is_on_its_way_are_saved():
    out = _run(
        """
await openDocument(1);
server.slow["GET 2"] = 60;
const opening = openDocument(2);
await wait(20);
type(" and more");
await opening;
await wait(30);
"""
    )
    assert out["rows"]["1"] == "one and more", out
    assert (out["open"], out["screen"], out["rows"]["2"]) == (2, "two", "two"), out


def test_words_typed_while_a_blank_page_is_on_its_way_are_saved():
    out = _run(
        """
await openDocument(1);
const opening = startBlankDocument();
type(" and more");
await opening;
await wait(30);
"""
    )
    assert out["rows"]["1"] == "one and more", out
    assert (out["open"], out["screen"]) == (None, ""), out


def test_a_new_document_still_being_made_keeps_its_words_when_another_opens():
    out = _run(
        """
server.slow.create = 60;
type("fresh thought");
await wait(5);
await openDocument(2);
await wait(100);
"""
    )
    assert out["rows"].get("101") == "fresh thought", out
    assert "102" not in out["rows"], f"the opened document was saved as a second one: {out}"
    assert (out["open"], out["screen"], out["rows"]["2"]) == (2, "two", "two"), out


@pytest.mark.parametrize("act", ["await deleteDocumentWithUndo(currentDoc); await loadDocumentsNow();", "await archiveDocumentWithUndo(currentDoc);"])
def test_a_document_that_leaves_is_let_go_and_another_opens(act):
    """Opened by a click (so the loader has not settled that open), then deleted or archived."""
    out = _run(f"await loadDocumentsNow();\nawait openDocument(2);\n{act}\nawait wait(20);")
    assert out["open"] == 1, out
    assert out["screen"] == "one", out


@pytest.mark.parametrize("act, call", [("deleteDocumentWithUndo", "DELETE /documents/2"), ("archiveDocumentWithUndo", "PUT /documents/2/archive")])
def test_words_in_the_autosave_pause_are_saved_before_the_document_leaves(act, call):
    out = _run(f'await openDocument(2);\ntype(" and more");\nawait {act}(currentDoc);')
    assert call in out["log"], out
    assert out["rows"]["2"] == "two and more", out


def test_a_document_binned_elsewhere_leaves_the_screen_when_the_page_is_read_again():
    assert 'document.addEventListener("docs-landed", docLeaveIfGone);' in documents_text(), "the loader's own event runs it"
    out = _run("await openDocument(2);\nserver.gone.add(2);\nawait loadDocumentsNow();\nawait docLeaveIfGone();\nawait wait(20);")
    assert (out["open"], out["screen"]) == (1, "one"), out


def test_a_document_binned_elsewhere_keeps_words_not_saved_yet_on_screen():
    out = _run('await openDocument(2);\nserver.gone.add(2);\ntype(" and more");\nawait loadDocumentsNow();\nawait docLeaveIfGone();\nawait wait(20);')
    assert out["screen"] == "two and more", out


def test_a_document_only_missing_from_the_list_stays_open():
    """One in another space, or archived: not in `docs`, still there to edit."""
    out = _run("await openDocument(2);\ndocs = [{ id: 1 }];\nawait docLeaveIfGone();")
    assert out["open"] == 2, out


def test_what_the_word_menu_learned_is_not_announced_as_a_setting():
    """"Word tune: 3 items to 4 items · Undo" came up over the writing every few words."""
    save = _function(documents_text(), "function docTuneSave() {")
    assert "word_tune" in save and "noHistory: true" in save, save
