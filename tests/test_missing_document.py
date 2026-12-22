"""Source text: a browser is needed to open a missing document.

Audit 1222 (a3): a link to a document that is gone said "Couldn't open that document: the one on screen is
unchanged", with Try again, over a list with nothing on screen. A 404 says it is not here and offers the bin."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_document_that_is_gone_says_so_and_offers_the_bin():
    js = frontend_text("documents-surface.js")
    assert '.catch((error) => (error.status === 404 ? "gone" : null))' in js
    failed = js[js.index('if (!doc || doc === "gone") {') :]
    assert "docOpenFailed(doc, id);" in failed.split("return;")[0]
    ops = frontend_text("documents-export-ops.js")
    gone = ops[ops.index('if (doc === "gone")') :].split("\n")[0]
    assert "That document is not here. It may be in the bin." in gone
    assert "GO_TO_BIN.label, GO_TO_BIN.run" in gone and "Try again" not in gone
