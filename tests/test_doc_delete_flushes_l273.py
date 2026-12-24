"""Source text: this is browser behaviour, measured in the running app by a Playwright run (numbers in the commit); the test keeps the line that makes it so. L-documents-273: Delete saves the words typed inside the autosave pause first."""

from pathlib import Path

OPS = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "documents-export-ops.js").read_text(encoding="utf-8")


def test_delete_flushes_a_pending_save_before_the_delete_request():
    """The flush is `docFlushBeforeLeaving` since archive and Redo take it too; the order is run in node by test_doc_lost_words_1222.py."""
    body = OPS.split("async function deleteDocumentWithUndo", 1)[1]
    assert body.index("await docFlushBeforeLeaving(doc.id)") < body.index('method: "DELETE"')
    flush = OPS.split("async function docFlushBeforeLeaving", 1)[1].split("\n  }\n", 1)[0]
    assert "await saveDocument({ silent: true })" in flush
