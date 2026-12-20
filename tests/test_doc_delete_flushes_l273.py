"""Source text: this is browser behaviour, measured in the running app by a Playwright run (numbers in the commit); the test keeps the line that makes it so. L-documents-273: Delete saves the words typed inside the autosave pause first."""

from pathlib import Path

OPS = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "documents-export-ops.js").read_text(encoding="utf-8")


def test_delete_flushes_a_pending_save_before_the_delete_request():
    body = OPS.split("async function deleteDocumentWithUndo", 1)[1]
    assert body.index("saveDocument({ silent: true })") < body.index('method: "DELETE"')
