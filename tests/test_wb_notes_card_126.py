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


def test_a_note_with_files_shows_them_in_the_list_and_on_its_card():
    #: The owner, 2026-12-22: "notes with files arent rendered".
    assert "renderWbLibrary.files = (entry) =>" in JS and "attachmentIconClass(files[0].url, files[0].name)" in JS
    assert "renderWbLibrary.cardFiles = (card, entry) =>" in JS and "attachmentChip({" in JS
    board = (ROOT / "js" / "whiteboard.js").read_text()
    assert "if (!renderWbLibrary.cardFiles(this, entry) && !thumbSrc) contentEl.textContent" in board
    #: A press on a file is not the start of a drag.
    assert ".wb-card-open, .att-chip" in board
    assert "i.wb-library-item-thumb {" in CSS and ".wb-card-files {" in CSS
