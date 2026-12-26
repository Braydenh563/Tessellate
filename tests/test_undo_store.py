"""Undo histories survive a reload (INBOX 553(b), the owner's decision;
WHITEBOARD_PLAN decision 17 as amended).

The round trip is driven in a browser by
`scratchpad/ui-sweeps/mmdoc1005-undoreload.js` (a map's two typed topics and
a document's edit, reloaded, then Ctrl+Z); these pin the wiring the sweep
relies on and the two rules that keep it safe.
"""

from __future__ import annotations

from tests._app_js import frontend_text, documents_text
import re
from pathlib import Path
from tests._js_scope import unwrapped

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
STORE = unwrapped((JS / "undo-store.js").read_text(encoding="utf-8"))
APP = (JS / "app.js").read_text(encoding="utf-8")
WB = frontend_text("whiteboard.js")
DOCS = documents_text()


def test_the_store_loads_first_in_the_library_bundle():
    bundle = re.search(r"library: \[(.*?)\]", (JS / "lazy-entries.js").read_text(encoding="utf-8"), re.S).group(1)
    files = re.findall(r'"(/js/[^"]+)"', bundle)
    #: documents-warm.js goes ahead of it (L-documents-83: the Documents fetches start while the bundle arrives); it reads no history.
    assert files[:2] == ["/js/documents-warm.js", "/js/undo-store.js"]
    assert "undo" not in (JS / "documents-warm.js").read_text(encoding="utf-8").lower()


def test_it_keeps_a_hundred_steps_on_this_device():
    assert "const UNDO_STORE_MAX = 100;" in STORE
    assert "indexedDB.open(" in STORE
    assert "fetch(" not in STORE and "apiJson(" not in STORE


def test_a_board_writes_only_after_its_stored_history_was_read():
    """Otherwise an open quicker than the read would store an empty history
    over the real one."""
    update = WB[WB.index("function wbUpdateUndoRedoButtons()"):][:900]
    assert "wbHistoryRead.has(wbHistoryBoard)" in update
    #: The key is picked first since L-whiteboard-70 (the page board's, or an embed's own),
    #: each only once its stored copy was read; the write uses that key alone.
    assert "wbHistoryRead.has(wbHistoryBoard) && wbHistoryBoard !== \"default\" ? `board:${wbHistoryBoard}` : null" in update
    assert "live.historyRead ? live.undoKey : null" in update
    assert "storeKey) undoStorePut(storeKey," in update


def test_a_document_history_comes_back_only_over_its_own_text():
    restore = DOCS[DOCS.index("function docHistoryRestore("):][:900]
    assert "stored.doc !== text" in restore
    #: The editor's text is read through `docStr` since audit 1028 D19 (7add0bf,
    #: joined once per version); the check itself is unchanged.
    assert "docStr(docCmView.state.doc) !== text" in restore


def test_the_lock_empties_the_store():
    watch = DOCS[DOCS.index("function docWatchLock()"):][:3000]  #: the once-per-lock guard and its comments (L-documents-262) lengthened the handler
    assert "undoStoreClear()" in watch
