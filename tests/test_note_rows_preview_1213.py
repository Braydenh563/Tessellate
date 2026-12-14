"""Source text: the row is drawn by two script files and a stylesheet; the sweep in the session scratchpad measures it.

Collapsed Notes rows (owner, 2026-12-13): the gist and title lines drop their markdown marks,
a sketch, image or file attachment gets the same small thumb as a pasted picture, and the thumb
sits in one place (before the first text of the row) whether or not the note has a title."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parents[1]
#: The rows rules sit in the Notes lazy sheet, off the boot CSS budget.
CSS = (ROOT / "frontend" / "css" / "sidebar-folds-lazy.css").read_text(encoding="utf-8")


def _entry_card() -> str:
    return (ROOT / "frontend" / "js" / "entry-card.js").read_text(encoding="utf-8")


def test_the_gist_and_the_title_go_through_the_markdown_strip() -> None:
    card = _entry_card()
    assert "gist.textContent = stripMarkdownPreview(entry.gist)" in card
    assert "titleEl.textContent = stripMarkdownPreview(entry.title)" in card


def test_one_function_places_the_row_thumb_and_it_runs_after_every_fill() -> None:
    js = app_js_text()
    assert "function noteRowGlance(" in js
    body = js.split("function noteRowGlance(", 1)[1].split("\n}\n", 1)[0]
    # before the first text of the row: the title when there is one, else the text itself
    assert '.entry-title' in body and ".prepend(" in body
    # a sketch or image attachment is its picture, any other file is a glyph tile
    assert "attachmentObjectUrl" in body and "attachmentIconClass" in body and "is-file" in body
    assert "noteRowGlance(content, li, entry)" in _entry_card()



def test_the_file_tile_is_drawn_like_the_picture_thumb() -> None:
    assert ".entry-list.is-rows li:not(.row-expanded) .entry-row-thumb" in CSS
    assert "text-align: center" in CSS.split(".entry-row-thumb {", 1)[1].split("}", 1)[0]
    assert "inline-size: var(--control-h-dense)" in CSS
