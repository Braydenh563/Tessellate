"""Source text: the dialog is drawn in the browser; this pins the markup ids and the save path.

L-general-704: the quick note takes a pasted highlight with its source address and title,
saved as a quote with its link and the `source_url`/`source_title` fields a card badge reads."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend" / "js" / "quick-note.js").read_text(encoding="utf-8")
SRC = (ROOT / "frontend" / "js" / "quick-note-source.js").read_text(encoding="utf-8")
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")



def test_the_dialog_has_a_source_row_behind_a_toggle() -> None:
    for ident in ("quick-note-source", "quick-note-source-url", "quick-note-source-title", "quick-note-source-toggle"):
        assert f'id="{ident}"' in HTML, ident
    assert 'id="quick-note-source" class="row hidden"' in HTML
    assert "Source adds the address and title" in HTML  # help moves with the UI


def test_a_source_makes_the_note_a_quote_with_its_fields() -> None:
    assert "clippingMarkdown(content, src.source)" in JS
    assert "...src.fields" in JS
    assert "source_url: url, source_title: title" in SRC
    assert "createNoteSafely.source = " in SRC
    assert "https?:\\/\\/" in SRC  # a non-http address is refused before the request
    assert '"/js/quick-note.js", "/js/quick-note-source.js"' in (ROOT / "frontend" / "js" / "app.js").read_text(encoding="utf-8")
