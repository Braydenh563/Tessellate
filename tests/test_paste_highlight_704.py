"""Source text: the dialog is browser code; the app run is scratchpad-driven.

Paste a highlight (L-general-704): a box for a passage copied from elsewhere,
with the address and title it came from, saved as a quote note carrying
`source_url` and `source_title` (the same note a web clipping makes).
"""

from __future__ import annotations

from pathlib import Path

from tessellate.ai import help_chat

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_the_dialog_saves_through_the_clipping_note_and_checks_the_address():
    src = _read("gesture-kit.js")
    body = src[src.index("function pasteHighlight") : src.index("//: The file's whole surface")]
    assert "saveSelectionAsNote(text, { source:" in body
    assert "^https?:\\/\\/" in body and "dialogHead(" in body and "wireBackdropClose(" in body
    assert "stacked-label" in body and "role" in body
    assert "pasteHighlight" in src.split("Object.assign(window,")[1]
    assert '"pasteHighlight"' in _read("lazy-entries.js")


def test_it_is_a_palette_row_with_its_line_of_help_and_a_guide_line():
    row = next(line for line in _read("app-features.js").splitlines() if "Paste a highlight" in line and 'label: "ph:' in line)
    assert "about:" in row and "pasteHighlight()" in row
    topic = next(t for t in help_chat.HELP_TOPICS if t["id"] == "web-clipper-bookmark")
    assert "Paste a highlight" in topic["body"]
