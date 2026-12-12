"""Source text: the tab move and the parked editor happen in the browser (navigation-tabs.js, phone-shell.js), which pytest cannot run.

An open document survives a move to another top tab and the Library press brings it back (L-documents-184),
as it does for a board or map; pressed again from the document it is the Library list.
Measured 2026-12-12 in the app (port 8804): open, chat, Library gave tab documents with the editor visible and the draft kept."""
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]

SHELL = frontend_text("phone-shell.js")
TABS = frontend_text("navigation-tabs.js")
SURFACE = frontend_text("documents-surface.js")


def test_leaving_the_documents_page_parks_an_open_document():
    assert 'else if (from === "documents") window.docParked = typeof docIsOpen === "function" && docIsOpen();' in TABS
    assert 'if (name === "library" || name === "documents") window.docParked = false;' in TABS
    assert "const docIsOpen = () => Boolean(currentDoc);" in SURFACE
    raw = (ROOT / "frontend" / "js" / "documents-surface.js").read_text(encoding="utf-8")
    assert "Object.assign(window, { docIsOpen," in raw


def test_the_library_press_returns_to_the_parked_document_only_from_another_tab():
    guard = 'button.dataset.tab === "library" && window.docParked && !button.classList.contains("active")'
    assert guard in SHELL
    assert SHELL.index(guard) < SHELL.index('switchTab(button.dataset.tab);')
    assert 'switchTab("documents");' in SHELL.split(guard)[1][:80]
