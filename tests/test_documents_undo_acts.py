"""DOCUMENTS_PLAN 24 row 1 (Brief 76): every act on a document is one undo step.

Each act that reaches the server goes through `offerUndo` or `pushUndo`
(status.js, rule 1.8) with the server's own inverse as its undo, and on an
open document Ctrl+Z walks whichever history holds the newer step
(`appStackIsNewer`). Driven for real by `scratchpad/ui-sweeps/docacts76.js`.
"""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, app_js_text, documents_text

#: documents-history.js holds the history dialog (docs-1101, DC13): one closure, so its functions are indented.
def _app() -> str:
    """Built per use, not held from collection on: the app's code plus a file is 27 MB a copy."""
    return app_js_text() + documents_text() + (JS_DIR / "documents-history.js").read_text(encoding="utf-8")


def _body(name: str) -> str:
    match = re.search(rf"^ *(?:async\s+)?function\s+{name}\s*\(", _app(), re.M)
    assert match, f"{name} is missing"
    rest = _app()[match.end():]
    end = re.search(r"^ *(?:async\s+)?function\s", rest, re.M)
    return rest[: end.start() if end else len(rest)]


ACTS = {
    "renameDocumentWithUndo": "() => put(before)",
    "archiveDocumentWithUndo": "/unarchive",
    "offerCreateUndo": "/restore",
    "unlinkDocNoteWithUndo": "docSetNoteLink(docId, note.id, true)",
    "docBookmarkWithUndo": "docSetBookmark(docId, bookmarkId, !attached)",
    "restoreDocVersionWithUndo": "docPutFields(docId, before)",
    "docDictionaryAdd": "without",
    "deleteDocumentWithUndo": "/restore",
}


def test_every_document_act_goes_through_the_one_stack():
    for name, inverse in ACTS.items():
        body = _body(name)
        assert "offerUndo(" in body or "pushUndo(" in body, name
        assert inverse in body, f"{name}: its undo is not the server's inverse"


def test_the_handlers_call_the_acts():
    for call in (
        "renameDocumentWithUndo(doc, next)",
        "archiveDocumentWithUndo(doc)",
        "offerCreateUndo(doc)",
        "unlinkDocNoteWithUndo(note)",
        "docBookmarkWithUndo(bookmark.id, false)",
        "docBookmarkWithUndo(Number(select.value), true)",
        "restoreDocVersionWithUndo(entry)",
    ):
        assert call in _app(), call


def test_a_restore_is_one_step_not_a_confirm():
    body = _body("docHistoryRow")
    assert "restoreDocVersionWithUndo(entry)" in body
    assert "Restore it" not in body
    #: Outside the editor's history, so Ctrl+Z does not undo it twice. The
    #: write takes a `keep` flag since replace-all's undo (audit 1031 DC4) keeps
    #: its own step; a restore leaves it at its default, outside the history.
    assert "function docWriteOutsideHistory(text, keep = false)" in _app()
    assert "addToHistory.of(keep)" in _body("docWriteOutsideHistory")


def test_a_fix_is_its_own_step_in_the_editor():
    #: Fix all and a repeated finding's Change all share one body, docProseFixEach (DOCUMENTS_PLAN 29).
    for name in ("docProseFix", "docProseFixEach"):
        body = _body(name)
        assert body.index("docUndoBreak()") < body.index("box.value =")


def test_ctrl_z_walks_the_newer_history_on_a_document():
    body = _body("appStackIsNewer")
    assert "window.docUndoAt" in body and "window.docRedoAt" in body
    assert "!appStackIsNewer(dir)" in _body("surfaceHistory")
    assert "docHistoryStamp(update);" in _body("docCmUpdate")
    # performUndo/performRedo queue their *Now bodies (historyQueue), which hold the logic.
    assert 'surfaceHistory("redo")' in _body("performRedoNow")
    assert "action.undoneAt = Date.now();" in _body("performUndoNow")


def test_version_history_names_versions_and_compares_side_by_side():
    """DOCUMENTS 24 row 4: named versions (one undo step each), a Named
    filter, the diff side by side on the rows `docRenderDiff` drew, and the
    prompt that names one reachable from inside the modal history."""
    assert "offerUndo(" in _body("docSetVersionName")
    assert "offerUndo(" in _body("docNameCurrentVersion")
    assert "docDiffSplitLayout(host, opts.split)" in _body("docRenderDiff")
    assert 'docHistoryFilter === "named"' in _body("renderDocHistoryList")
    assert "docIdeCall(\"docIdeCompareWith\", entry.id" in _body("docHistoryRowMenu")
    #: The history is a sheet (L-world-class-131), so its prompt is the plain `promptDialog`
    #: over it: nothing is inert behind a sheet, and `docPromptInModal` is gone.
    assert "promptDialog(" in _body("docNameCurrentVersion")
    assert "docPromptInModal" not in app_js_text()
    from tests._app_js import INDEX_HTML

    html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'id="doc-history-name"' in html and 'data-history-filter="named"' in html


def test_the_open_paints_the_text_before_the_panels():
    """DOCUMENTS 25 row 7: no reconfigure that changes nothing, and the outline,
    prose check and side panels a frame after the text (measured open of a
    241-line file: 1,679 to 1,981ms at 390 before, 367 to 782 after)."""
    opener = _body("openDocument")
    assert "docAfterFirstPaint(seq, () => {" in opener
    after_paint = opener[opener.index("docAfterFirstPaint(seq"):]
    #: The prose pass goes further, to idle, on an open (L-world-class-40); still after the paint.
    assert "renderDocOutline();" in after_paint and "renderDocTools(() => seq === docOpenSeq);" in after_paint
    assert "if (seq === docOpenSeq) paint();" in _body("docAfterFirstPaint")
    assert "docCmPartIs(docCmParts.live, on)" in _body("docSetLiveDecorations")
    assert "docCmPartIs(docCmParts.gutter, docFenceGutterOn())" in _body("docCmSyncGutter")
    #: The findings are repainted once, by the prose check after first paint.
    assert "docResetDocument(doc.content, doc.id, { repaint: false });" in opener
    assert "syncDocFileType({ prose: false });" in opener


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_ctrl_z_in_the_editor_takes_the_newer_step():
    """The history panel says "Ctrl+Z takes it back"; the editor's chord reached its own history only,
    where a restore is not a step, and did nothing. It picks as the status bar's pair does."""
    text = (JS_DIR / "documents-view.js").read_text(encoding="utf-8")
    start = text.index("  const step = (dir) => {")
    end = text.index("\n  };\n", start) + 5
    step, chord = text[start:end], text[end:][:2000]
    assert 'step("redo")' in chord and 'step(key === "z" ? "undo" : "redo")' in chord
    assert "docUndo()" not in chord and "docRedo()" not in chord
    script = f"""
    let newer; const log = [];
    const appStackIsNewer = (dir) => newer[dir];
    const performUndo = () => log.push("app undo"), performRedo = () => log.push("app redo");
    const docUndo = () => log.push("doc undo"), docRedo = () => log.push("doc redo");
    {step}
    newer = {{ undo: true, redo: false }}; step("undo"); step("redo");
    newer = {{ undo: false, redo: true }}; step("undo"); step("redo");
    console.log(log.join("|"));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "app undo|doc redo|doc undo|app redo"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_history_panel_follows_the_document_on_screen():
    """It stayed open over the next document, listing the first one's versions, and its Restore asked the
    new document for them."""
    text = (JS_DIR / "documents-history.js").read_text(encoding="utf-8")
    start = text.index('  document.addEventListener("doc-shown"')
    listener = text[start : text.index("\n  });\n", start) + 6]
    script = f"""
    const log = []; let hear;
    const dialog = {{ open: true, dataset: {{ docId: "1" }}, close: () => log.push("close") }};
    const $ = (id) => (id === "doc-history-dialog" ? dialog : null);
    const openDocHistory = () => log.push("reload");
    const document = {{ addEventListener: (_, fn) => (hear = fn) }};
    {listener}
    hear({{ detail: {{ id: 1 }} }}); hear({{ detail: {{ id: 2 }} }}); hear({{ detail: null }});
    dialog.open = false; hear({{ detail: {{ id: 3 }} }});
    console.log(log.join("|"));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "reload|close"


def test_a_restore_saves_the_words_on_screen_first():
    body = _body("restoreDocVersionWithUndo")
    assert body.index("await docFlushBeforeLeaving(docId)") < body.index("docText()")


def test_a_restore_is_a_step_of_the_editors_history_too():
    """L-documents-3253: written outside it, the typing before a restore could never be undone."""
    assert "revisions/${entry.id}/restore`, { method: \"POST\" }), true)" in _body("restoreDocVersionWithUndo")
    write = _body("docWriteOutsideHistory")
    assert "CM.commands.redo, CM.commands.undo" in write and 'isolateHistory.of("full")' in write
