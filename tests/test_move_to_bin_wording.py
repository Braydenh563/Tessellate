"""Audit 1222 (b3): deleting worked four ways and only a note's said what happens. Where the bin and Undo are
there, the row says "Move to bin" and nothing is asked first."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_boards_and_documents_say_move_to_bin_and_ask_nothing():
    for name, what in (
        ("boards-gallery.js", "board"),
        ("documents-surface.js", "document"),
        ("library-docs-images.js", "document"),
        ("library-render.js", "document"),
    ):
        js = frontend_text(name)
        assert f'makeMenuItem("ph:trash Move to bin", "Move this {what} to the bin"' in js, name
        assert f'makeMenuItem("ph:trash Delete", "Delete this {what}"' not in js, name
    ops = frontend_text("documents-export-ops.js")
    helper = ops[ops.index("async function deleteDocumentWithUndo(") :][:600]
    assert "confirmDialog" not in helper
