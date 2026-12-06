"""Source text: the drag itself needs a pointer and the tray, which the sweep drives; this pins the tag the rows carry (L-documents-176)."""

from __future__ import annotations

from pathlib import Path


def test_recent_rows_are_tagged_as_documents() -> None:
    text = (Path(__file__).resolve().parents[1] / "frontend/js/documents-surface.js").read_text()
    start = text.index('li.className = "doc-item"')
    assert "obj: `document:${doc.id}`" in text[start : start + 900]
