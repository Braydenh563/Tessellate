"""Source text: the browser has no runner here, so the one-fetch open is read as text (the request counts below are the Playwright measurement).

Measured with Playwright `page.on('request')` on a fresh data dir: a cold open
of #/docs sent GET /documents/9 twice and a later open of another document
sent GET /documents/8 twice, the second from the breadcrumb code asking again
for `parents`, which the first response already carries. Now one each. Read as
source text, the browser having no runner here."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_breadcrumb_reads_parents_from_the_document_it_was_shown():
    text = (ROOT / "frontend/js/documents-subpages.js").read_text(encoding="utf-8")
    start = text.index("async function crumbs(")
    body = text[start:text.index("const open = (p)", start)]
    assert "Array.isArray(shown.parents)" in body, "reuse the open document's parents"
    assert body.count("apiJson(") == 1, "the one fetch is only the fallback for a document without parents"
    assert "crumbs(event.detail)" in text and "crumbs(currentDoc)" in text
    assert "crumbs(event.detail.id)" not in text and "crumbs(currentDoc.id)" not in text
    assert "crumbs({ id: currentDoc.id })" in text, "a write may move the parents: that one still asks"


def test_the_server_sends_parents_with_the_document():
    text = (ROOT / "src/tessellate/api/routes_documents.py").read_text(encoding="utf-8")
    assert 'body["parents"]' in text
