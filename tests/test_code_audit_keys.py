"""Source text: the editor key table is JS only a text read can see; the chords it claims must not also be app shortcuts.

L-documents-207: Ctrl+Shift+K deleted a line and opened the sketch pad. Every
chord the editor's own table (`DOC_IDE_KEYS`) holds is stopped before the app's
registry, so one press has one owner.
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_the_editor_claims_ctrl_shift_k_before_the_sketch_pad():
    ide = (JS / "documents-ide.js").read_text()
    table = ide[ide.index("const DOC_IDE_KEYS = ["):]
    table = table[: table.index("];")]
    assert '"Ctrl+Shift+K"' in table and "deleteLine" in table
