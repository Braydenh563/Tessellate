"""Citing has a visible door (L-documents-9604).

Source text: the button, its wiring and the picker's exclusion are markup and a
few lines inside browser-only scripts; no node region holds them.
"""

from pathlib import Path

FRONT = Path(__file__).resolve().parents[1] / "frontend"


def read(name: str) -> str:
    return (FRONT / name).read_text(encoding="utf-8")


def test_the_documents_bar_has_a_cite_button() -> None:
    assert 'id="doc-cite"' in read("surfaces/documents.html")
    assert "doc-cite " in read("index.html")
    assert "docCite.atCursor()" in read("js/documents-focus.js")
    assert "#tab-documents.doc-is-code #doc-cite" in read("css/library-lazy.css")


def test_find_anything_has_citing_with_and_without_a_document() -> None:
    assert 'words: "citation reference bibliography' in read("js/documents-commands.js")
    assert '"ph:quotes Cite a source"' in read("js/app-features.js")


def test_the_open_document_is_not_offered_as_its_own_source() -> None:
    assert 'kind === "document" && id === self' in read("js/documents-cite-form.js")
    picker = read("js/library-pick.js")
    assert "exclude.has(row.id, kind)" in picker
    assert 'exclude?.has(entry.id, "note")' in picker
