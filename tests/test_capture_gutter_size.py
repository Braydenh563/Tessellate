"""Source text: the offset shows only in a drawn browser, measured by scratchpad/ui-sweeps/gutter.js. Capture's number column takes the size of the words it counts.

The numbers are 0.8em of the column. Capture's words are the body size while
the editor's own is smaller, so the numbers sat 1.6px off their lines'
baselines (`scratchpad/ui-sweeps/gutter.js`, which measures all four places).
"""

from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "09-editor.css"


def test_captures_number_column_is_the_body_size() -> None:
    text = CSS.read_text(encoding="utf-8")
    assert "#capture .note-surface .cm-editor .cm-gutters {\n  font-size: var(--text-body);\n}" in text
