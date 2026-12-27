"""A `[[document]]` link on a note card shows the Documents page, not only its address.

It opened the document behind the Notes page: the address changed and nothing else did."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_every_opener_of_a_document_shows_the_documents_page():
    """Source text: the link's click handler is built inside `renderNoteInline` and has no seam of its own."""
    js = frontend_text("notes-list-late.js")
    assert 'target.kind === "document") switchTab("documents").then(() => openDocument(target.doc.id))' in js


def test_its_tooltip_says_it_is_a_document():
    """Source text: the title is set inside the DOM builder; a blind tester read "the note starting" on a document."""
    assert 'mapTarget?.kind === "document" ? `Open the document' in frontend_text("notes-list-late.js")
