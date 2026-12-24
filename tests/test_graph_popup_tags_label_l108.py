"""Source text: a visible label is markup and CSS laid out by the browser; it was measured in the running app.

L-graph-108: the node popup's tags box had only a placeholder and an
`aria-label`, so once it held text nothing on screen said what it was. Intent
kept, place moved (owner, 2026-12-22): the tags are chips in the card's
properties table, and "Tags" is their row's label, on their own line."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_tags_have_a_visible_label_on_their_own_row() -> None:
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8") + (ROOT / "frontend" / "surfaces" / "graph.html").read_text(encoding="utf-8")
    assert re.search(r'<dt>Tags</dt>\s*<dd id="graph-popup-tagrow">', html)


def test_the_field_that_adds_one_names_itself() -> None:
    late = (ROOT / "frontend" / "js" / "note-cards-late.js").read_text(encoding="utf-8")
    assert 'input.setAttribute("aria-label", "Add a tag");' in late
