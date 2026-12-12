"""Source text: the documents deep audit of 2026-12-12 (L-documents-185..205); each fix is
browser behaviour (a lock timer, a purge, an export pass) driven by hand in a Playwright
sweep, and these hold the wiring that sweep depends on so it cannot quietly come apart.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_private_spaces_closing_closes_the_open_private_document():
    """L-documents-185: the lock was learned only on the next input, and only notes were re-read."""
    lazy = _js("private-spaces.js")
    # A timeout asks the status once the idle minutes run out, with nobody at the keyboard.
    assert "function arm(" in lazy and 'await status();' in lazy.split("function arm(")[1].split("\n  }\n")[0]
    assert 'document.dispatchEvent(new CustomEvent("private-spaces-closed"));' in lazy
    surface = _js("documents-save.js")
    assert 'document.addEventListener("private-spaces-closed", docPrivateSpacesClosed);' in surface
    body = surface.split("function docPrivateSpacesClosed()")[1].split("\n  }\n")[0]
    assert "showNoDocument();" in body and "loadDocuments();" in body
    assert 'undoStoreClear.purged("document", id)' in body
    # A save refused with 423 is the same moment, not a kept copy of private words.
    assert 'error?.status === 423 && currentDoc?.is_private) return privateSpaces("closed")' in _js("documents-save.js")



def test_a_private_documents_undo_history_never_reaches_indexeddb():
    """L-documents-186: `memorymap-undo` held a private document's text while its space was locked."""
    persist = _js("documents-cm-load.js").split("function docHistoryPersist()")[1].split("\n  }\n")[0]
    assert "if (currentDoc?.is_private) return;" in persist
    assert persist.index("currentDoc?.is_private") < persist.index("undoStorePut(")


def test_a_failed_document_save_is_tried_again():
    """L-documents-187: "Retrying" was said and nothing retried until the next keystroke."""
    save = _js("documents-save.js")
    failure = save.split("function docSaveOnce(")[1].split("\n  }\n")[0]
    assert "docRetrySave(error);" in failure
    retry = save.split("function docRetrySave(")[1].split("\n  }\n")[0]
    assert "error.status < 500" in retry and "setTimeout(docRetryNow" in retry
    assert 'document.addEventListener("server-back", docRetryNow);' in save
    assert 'window.addEventListener("online", docRetryNow);' in save
    up = _js("status-banners.js").split("function noteServerUp()")[1].split("\n}\n")[0]
    assert 'document.dispatchEvent(new Event("server-back"));' in up


def test_a_hidden_comment_says_what_exports_do_and_word_footnotes_it():
    """L-documents-189: the row promised "never shown" while every export carried it, and .docx as raw `%%…%%`."""
    editor = _js("editor.js")
    row = next(line for line in editor.splitlines() if 'id: "comment"' in line)
    assert "never shown" not in row and "a footnote in exports" in row
    export = _js("documents-word.js").split("async function docWordExport()")[1].split("\n  }\n")[0]
    assert "docCommentFootnotes(" in export


def test_a_page_break_is_a_page_break_in_word():
    """L-documents-190: `\\newpage` reached the .docx as the paragraph "Page break" (0 `w:br w:type="page"`)."""
    blocks = _js("documents-word.js").split("function docWordBlocks(")[1]
    assert 'el.classList.contains("md-page-break")' in blocks and "new D.PageBreak()" in blocks
