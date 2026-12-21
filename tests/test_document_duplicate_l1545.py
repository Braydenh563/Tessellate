"""Source text: the copy is made in the browser through GET and POST /documents, so the two menus and their one function are read here; L-documents-1545, a document's menu has Duplicate.

Driven on a served app: Library > Documents, Essay draft > Duplicate -> "Essay draft
(copy)" with the same text, Ctrl+Z bins it; the Documents tab's list menu does the
same through the same function (3 rows, Undo back to 2).
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
PIECE = (JS / "documents-subpages.js").read_text(encoding="utf-8")
SURFACE = (JS / "documents-surface.js").read_text(encoding="utf-8")


def test_the_library_rows_offer_duplicate_first():
    rows = PIECE[PIECE.index("function menuItems(doc)") :][:400]
    assert rows.index('"ph:copy Duplicate"') < rows.index('"ph:file-plus New sub-page"')


def test_the_documents_list_uses_the_same_function():
    assert "docSubpagesPiece.duplicate(doc)" in SURFACE
    assert "duplicate }" in PIECE[PIECE.index("docSubpagesPiece: {") :][:120]


def test_the_copy_keeps_text_kind_and_place_and_is_undoable():
    body = PIECE[PIECE.index("async function duplicate(doc)") :][:1200]
    for part in ("content: full.content", "file_type: full.file_type", "parent_id: full.parent_id", "(copy)", "offerUndo("):
        assert part in body, part
    # The title stays inside the 200-character field with " (copy)" on it.
    assert ".slice(0, 193)" in body
