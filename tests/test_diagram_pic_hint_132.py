"""Source text: the behaviour needs a browser, measured in the sweep noted below; this pins the code. L-whiteboard-132: the "pick a block in the list" line rides in the picture's corner, never a row of its own.

Measured 2026-12-20, ER diagram at 1440: the hint paragraph is hidden (0px tall), the picture carries the line as data and aria-description.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "frontend" / "js" / "diagram-kinds.js").read_text()
CSS = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text()


def test_picture_only_hint_is_not_in_the_note_row():
    assert 'S.note.classList.toggle("hidden", Boolean(parsed));' in JS
    assert "S.fig.dataset.picHint = picHint" in JS and 'S.fig.setAttribute("aria-description", picHint)' in JS


def test_hint_draws_as_a_one_line_corner_label():
    block = CSS.split(".dgm-picture[data-pic-hint]::after {")[1].split("}")[0]
    assert "content: attr(data-pic-hint)" in block and "position: absolute" in block and "white-space: nowrap" in block
