"""Source text: the cards need the notebook and a browser; this pins the card's parts and its grid, measured in the app.

L-whiteboard-126: the board's Notes list cards read as the library's note card: a name, a gist line, the kind and date,
and a thumbnail when the note holds a picture.

Measured 2026-12-20, 1440x900, two notes (one with an inline picture): each card 82px, "Note · Dec 20, 2026" under the gist,
the picture note has a 2.5rem square at its left, and no card scrolls sideways.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "frontend"
JS = (ROOT / "js" / "whiteboard-boards.js").read_text()
CSS = (ROOT / "css" / "library-lazy.css").read_text()


def test_card_has_meta_and_thumbnail():
    assert 'meta.className = "wb-library-item-meta";' in JS
    assert "shortDate(entry.edited_at || entry.created_at)" in JS
    assert 'className: "wb-library-item-thumb"' in JS and 'li.classList.add("has-thumb");' in JS


def test_thumbnail_sits_in_a_grid_column():
    assert ".wb-library-item.has-thumb {\n  display: grid;\n  grid-template-columns: var(--control-h-touch) minmax(0, 1fr);" in CSS
    assert ".wb-library-item-meta {" in CSS
